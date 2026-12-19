"""The ONLY module that calls an AI SDK. Provider chosen by LLM_PROVIDER (gemini | openai).

Uses each provider's native structured-output mode with the Pydantic schema, temperature 0,
a shared requests-per-minute limiter, retries with backoff on rate limits / server errors, and one
re-ask when the output does not validate. Gemini requests have a timeout, and connect over IPv4
when IPv6 to Google is unreachable (docs/ASSUMPTIONS.md T5).
"""

from __future__ import annotations

import json
import logging
import re
import socket
import threading
import time
from typing import Any, Callable, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODELS = {"gemini": "gemini-3.5-flash-lite"}  # free tier, fast (docs/ASSUMPTIONS.md L1)
DEFAULT_RPM = {"gemini": 12, "openai": 60}
MAX_ATTEMPTS = 6
REQUEST_TIMEOUT_S = 60  # per Gemini request; a timed-out call is retried like a 5xx (T3, T5)
GEMINI_HOST = "generativelanguage.googleapis.com"


class LLMError(Exception):
    """The AI call failed after retries; the file is 'could not be assessed: extraction failed'."""


class QuotaExhausted(LLMError):
    """Daily quota used up. Retrying today will not help; cached results are kept."""


class InvalidOutput(LLMError):
    """The AI output did not match the schema, even after one re-ask."""


class LLMClient(Protocol):
    provider: str
    model: str

    def generate(self, system: str, user: str, schema: type[T], retry_user: Any = None) -> tuple[T, dict[str, Any]]:
        """Return (validated object, raw JSON dict). `retry_user(error)` builds the re-ask prompt."""


class RateLimiter:
    """At most `rpm` calls per minute across all threads (evenly spaced)."""

    def __init__(self, rpm: int):
        self.interval = 60.0 / max(1, rpm)
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next)
            self._next = start + self.interval
        if start > now:
            time.sleep(start - now)


_RETRY_DELAY_RE = re.compile(r"retry(?:Delay| in)['\": ]*([\d.]+)\s*s", re.IGNORECASE)


def _suggested_delay(message: str) -> float | None:
    m = _RETRY_DELAY_RE.search(message)
    return float(m.group(1)) if m else None


def is_transient_network_error(exc: Exception) -> bool:
    """Dropped connections, resets and timeouts are worth retrying (e.g. httpx RemoteProtocolError:
    "Server disconnected without sending a response")."""
    if isinstance(exc, (ConnectionError, TimeoutError)):
        return True
    # httpx2 / httpcore2 are the drop-in forks the Gemini SDK uses when they are installed.
    return any(cls.__module__.split(".")[0] in ("httpx", "httpcore", "httpx2", "httpcore2")
               for cls in type(exc).__mro__)


def ipv6_unreachable(host: str, port: int = 443, timeout: float = 3.0,
                     resolve: Callable[..., Any] = socket.getaddrinfo,
                     connect: Callable[..., Any] = socket.create_connection) -> bool:
    """True when `host` has IPv6 and IPv4 addresses but a TCP connect over IPv6 fails.

    Some networks advertise IPv6 and then drop it. Python tries every IPv6 address before any IPv4
    one, each for the full timeout, so one request can take minutes (docs/ASSUMPTIONS.md T5).
    When in doubt this returns False and the default behaviour is kept.
    """
    try:
        infos = resolve(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return False
    v6 = [info[4] for info in infos if info[0] == socket.AF_INET6]
    v4 = [info[4] for info in infos if info[0] == socket.AF_INET]
    if not v6 or not v4:
        return False
    try:
        connect(v6[0][:2], timeout=timeout).close()
    except OSError:
        return True
    return False


class _BaseClient:
    provider = ""

    def __init__(self, model: str, rpm: int):
        self.model = model
        self.limiter = RateLimiter(rpm)

    # Subclasses implement one raw call returning the JSON text, and error classification.
    def _call(self, system: str, user: str, schema: type[BaseModel]) -> str:  # pragma: no cover
        raise NotImplementedError

    def _classify(self, exc: Exception) -> str:  # "retry" | "quota" | "fatal"
        raise NotImplementedError  # pragma: no cover

    def _call_with_retries(self, system: str, user: str, schema: type[BaseModel]) -> str:
        delay = 4.0
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self.limiter.wait()
            try:
                return self._call(system, user, schema)
            except Exception as exc:  # noqa: BLE001 - classified below
                kind = self._classify(exc)
                if kind == "quota":
                    raise QuotaExhausted(f"{self.provider} daily quota exhausted: {str(exc)[:300]}") from exc
                if kind == "fatal" or attempt == MAX_ATTEMPTS:
                    raise LLMError(f"{self.provider} call failed: {type(exc).__name__}: {str(exc)[:300]}") from exc
                wait = min(90.0, _suggested_delay(str(exc)) or delay)
                log.warning("%s call failed (attempt %d of %d), retrying in %.0f s: %s: %s",
                            self.provider, attempt, MAX_ATTEMPTS, wait, type(exc).__name__, str(exc)[:200])
                time.sleep(wait)
                delay = min(60.0, delay * 2)
        raise LLMError("unreachable")  # pragma: no cover

    def generate(self, system: str, user: str, schema: type[T], retry_user: Any = None) -> tuple[T, dict]:
        text = self._call_with_retries(system, user, schema)
        try:
            raw = json.loads(text)
            return schema.model_validate(raw), raw
        except (json.JSONDecodeError, ValidationError) as first_error:
            # One re-ask with the validation error (PRD §8 step 1).
            retry_prompt = retry_user(str(first_error)) if callable(retry_user) else user
            text = self._call_with_retries(system, retry_prompt, schema)
            try:
                raw = json.loads(text)
                return schema.model_validate(raw), raw
            except (json.JSONDecodeError, ValidationError) as second_error:
                raise InvalidOutput(f"output did not match the schema after one re-ask: {second_error}") from second_error


class GeminiClient(_BaseClient):
    provider = "gemini"

    def __init__(self, api_key: str, model: str, rpm: int):
        from google import genai  # imported here so the module loads without the SDK in tests
        from google.genai import types

        super().__init__(model, rpm)
        options: dict[str, Any] = {"timeout": REQUEST_TIMEOUT_S * 1000}  # the SDK takes milliseconds
        if ipv6_unreachable(GEMINI_HOST):
            import httpx  # already installed with the SDK; binding to an IPv4 address skips IPv6

            options["client_args"] = {"transport": httpx.HTTPTransport(local_address="0.0.0.0")}
            log.warning("IPv6 to %s is unreachable; Gemini requests will use IPv4 only", GEMINI_HOST)
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(**options))

    def _call(self, system: str, user: str, schema: type[BaseModel]) -> str:
        from google.genai import types

        response = self._client.models.generate_content(
            model=self.model,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=0,
                response_mime_type="application/json",
                response_schema=schema,
            ),
        )
        if not response.text:
            raise ValueError("empty response")
        return response.text

    def _classify(self, exc: Exception) -> str:
        from google.genai import errors

        if isinstance(exc, errors.APIError):
            message = str(exc)
            if exc.code == 429:
                return "quota" if "PerDay" in message or "per day" in message.lower() else "retry"
            if exc.code in (500, 502, 503, 504):
                return "retry"
            return "fatal"
        if isinstance(exc, ValueError):  # empty response
            return "retry"
        if is_transient_network_error(exc) or "timeout" in type(exc).__name__.lower():
            return "retry"
        return "fatal"


class OpenAIClient(_BaseClient):
    provider = "openai"

    def __init__(self, api_key: str, model: str, rpm: int):
        import openai

        super().__init__(model, rpm)
        self._client = openai.OpenAI(api_key=api_key)

    def _call(self, system: str, user: str, schema: type[BaseModel]) -> str:
        completion = self._client.chat.completions.parse(
            model=self.model,
            temperature=0,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format=schema,
        )
        content = completion.choices[0].message.content
        if not content:
            raise ValueError("empty response")
        return content

    def _classify(self, exc: Exception) -> str:
        import openai

        if isinstance(exc, openai.RateLimitError):
            return "quota" if "insufficient_quota" in str(exc) else "retry"
        if isinstance(exc, (openai.APIConnectionError, openai.APITimeoutError, openai.InternalServerError)):
            return "retry"
        if isinstance(exc, ValueError):
            return "retry"
        return "fatal"


def make_client(provider: str, model: str, gemini_api_key: str = "", openai_api_key: str = "",
                rpm: int | None = None) -> _BaseClient:
    provider = provider.lower()
    if provider == "gemini":
        if not gemini_api_key:
            raise LLMError("GEMINI_API_KEY is not set")
        return GeminiClient(gemini_api_key, model or DEFAULT_MODELS["gemini"], rpm or DEFAULT_RPM["gemini"])
    if provider == "openai":
        if not openai_api_key:
            raise LLMError("OPENAI_API_KEY is not set")
        if not model:
            raise LLMError("LLM_MODEL must be set when LLM_PROVIDER=openai")
        return OpenAIClient(openai_api_key, model, rpm or DEFAULT_RPM["openai"])
    raise LLMError(f"unknown LLM_PROVIDER {provider!r} (use gemini or openai)")
