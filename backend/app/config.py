"""Settings from environment variables (and `.env` at the project root, if present).

The evaluation date is not configurable here: it is a constant from the Scoring Rules
(`app.core.rules.EVALUATION_DATE`).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
DEFAULT_SQLITE_PATH = BACKEND_DIR / "data" / "app.db"


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    llm_model: str
    gemini_api_key: str
    openai_api_key: str
    database_url: str
    max_concurrency: int
    cors_origins: tuple[str, ...]
    prompt_version: str
    max_upload_mb: int = 10
    max_files: int = 500


def _env(name: str, default: str = "") -> str:
    # Values in .env.example carry trailing "# comments"; strip them defensively.
    value = os.getenv(name, default) or default
    return value.split(" #", 1)[0].strip()


def get_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    return Settings(
        llm_provider=_env("LLM_PROVIDER", "gemini").lower(),
        llm_model=_env("LLM_MODEL"),
        gemini_api_key=_env("GEMINI_API_KEY"),
        openai_api_key=_env("OPENAI_API_KEY"),
        database_url=_env("DATABASE_URL") or f"sqlite:///{DEFAULT_SQLITE_PATH}",
        max_concurrency=int(_env("MAX_CONCURRENCY", "4") or 4),
        cors_origins=tuple(o.strip() for o in _env("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()),
        prompt_version=_env("PROMPT_VERSION", "v1"),
        max_upload_mb=int(_env("MAX_UPLOAD_MB", "10") or 10),
        max_files=int(_env("MAX_FILES", "500") or 500),
    )
