"""Per-resume extraction: one resume per AI call, never two resumes in one prompt (PRD §9).

Caching is done by the caller (app/services), because core code never touches the database.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from app.core import prompts
from app.core.ingest import IngestResult
from app.core.schemas import ResumeExtraction


@dataclass(frozen=True)
class ExtractionOutput:
    extraction: ResumeExtraction
    raw: dict[str, Any]
    model: str
    duration_ms: int


def extract_resume(ingest: IngestResult, client) -> ExtractionOutput:
    """Send the visible evidence text (hidden text already removed) to the AI and parse the facts."""
    if not ingest.readable:
        raise ValueError("unreadable files are never sent for extraction")
    started = time.monotonic()
    parsed, raw = client.generate(
        prompts.EXTRACTION_SYSTEM_PROMPT,
        prompts.build_user_message(ingest.text),
        ResumeExtraction,
        retry_user=lambda error: prompts.build_retry_message(ingest.text, error),
    )
    return ExtractionOutput(parsed, raw, client.model, int((time.monotonic() - started) * 1000))
