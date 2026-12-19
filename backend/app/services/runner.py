"""Background processing of uploaded batches.

The upload request registers the files and returns a batch id at once; the work runs here on a
small thread pool so the API stays responsive while it polls status. One AI client is shared by
every batch so the provider rate limit applies across all of them.
"""

from __future__ import annotations

import concurrent.futures
import logging
import threading
from typing import Callable

from app.core import llm
from app.db import repo
from app.db.engine import Engine, session_scope
from app.db.models import FILE_ASSESSED, FILE_NOT_ASSESSED, FILE_QUEUED
from app.services import pipeline

log = logging.getLogger(__name__)

REASON_INTERRUPTED = "Could not be assessed: processing was interrupted (server restarted) – upload the file again"
REASON_TOO_LARGE = "Could not be read: file is larger than the {mb} MB upload limit"


def is_retryable(reason: str | None) -> bool:
    """Only AI failures are retried; an unreadable file stays unreadable."""
    return bool(reason) and (reason == pipeline.REASON_QUOTA or reason.startswith(pipeline.REASON_EXTRACTION_FAILED))


class BatchRunner:
    def __init__(self, engine: Engine, client_factory: Callable[[], llm.LLMClient], prompt_version: str,
                 file_workers: int = 4, batch_workers: int = 2):
        self.engine = engine
        self._client_factory = client_factory
        self._client: llm.LLMClient | None = None
        self._client_lock = threading.Lock()
        self.prompt_version = prompt_version
        self.file_workers = file_workers
        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=batch_workers, thread_name_prefix="batch")
        self._futures: dict[str, concurrent.futures.Future] = {}

    def client(self) -> llm.LLMClient:
        """The shared AI client, created on first use. Raises llm.LLMError when not configured."""
        with self._client_lock:
            if self._client is None:
                self._client = self._client_factory()
            return self._client

    def recover(self) -> list[str]:
        """Run at startup: files a previous process left half-done get a reason, never a silent gap."""
        with session_scope(self.engine) as s:
            return repo.mark_interrupted(s, REASON_INTERRUPTED)

    def submit(self, batch_id: str, files: list[tuple[int, str, bytes]]) -> concurrent.futures.Future:
        client = self.client()
        future = self._pool.submit(self._run, batch_id, files, client)
        self._futures[batch_id] = future
        return future

    def _run(self, batch_id: str, files: list[tuple[int, str, bytes]], client) -> None:
        try:
            pipeline.process_batch(self.engine, batch_id, files, client, self.prompt_version, self.file_workers)
        except Exception:  # noqa: BLE001 - pipeline already isolates files; this guards the batch status
            log.exception("batch %s failed", batch_id)
            with session_scope(self.engine) as s:
                for f in repo.list_batch_files(s, batch_id):
                    if f.status not in (FILE_ASSESSED, FILE_NOT_ASSESSED):
                        repo.set_file_status(s, f.id, FILE_NOT_ASSESSED, pipeline.REASON_EXTRACTION_FAILED)
                repo.refresh_batch_status(s, batch_id)

    def retry(self, batch_id: str) -> int:
        """Re-run AI extraction for files that failed only because of the AI (e.g. daily quota).

        Uses the stored reading of each file, so the original upload is not needed. Returns the
        number of files queued."""
        with session_scope(self.engine) as s:
            targets = []
            for f in repo.list_not_assessed(s, batch_id):
                if not is_retryable(f.reason):
                    continue
                ingest = repo.load_document(s, f.sha256, f.file_name)
                if ingest is not None and ingest.readable:
                    targets.append((f.id, ingest))
                    repo.set_file_status(s, f.id, FILE_QUEUED)
            if targets:
                repo.refresh_batch_status(s, batch_id)
        if not targets:
            return 0
        client = self.client()
        self._futures[batch_id] = self._pool.submit(self._retry, batch_id, targets, client)
        return len(targets)

    def _retry(self, batch_id: str, targets, client) -> None:
        for file_id, ingest in targets:
            try:
                pipeline.assess_document(self.engine, file_id, ingest, client, self.prompt_version)
            except Exception as exc:  # noqa: BLE001
                with session_scope(self.engine) as s:
                    repo.set_file_status(s, file_id, FILE_NOT_ASSESSED,
                                         f"{pipeline.REASON_EXTRACTION_FAILED} ({type(exc).__name__})")
        with session_scope(self.engine) as s:
            repo.refresh_batch_status(s, batch_id)

    def wait(self, batch_id: str, timeout: float | None = None) -> None:
        """Block until the batch's current work finishes (used by tests and scripts)."""
        future = self._futures.get(batch_id)
        if future is not None:
            future.result(timeout=timeout)

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
