"""Database tables. JSON columns use SQLAlchemy's portable JSON type (SQLite and Postgres)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, Column, Text, UniqueConstraint
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --- status values ------------------------------------------------------------------------------

BATCH_QUEUED, BATCH_PROCESSING, BATCH_DONE = "queued", "processing", "done"

FILE_QUEUED = "queued"
FILE_READING = "reading"
FILE_EXTRACTING = "extracting"
FILE_ASSESSED = "assessed"
FILE_NOT_ASSESSED = "not_assessed"  # unreadable or extraction failed; always has a reason
FILE_STATUSES = (FILE_QUEUED, FILE_READING, FILE_EXTRACTING, FILE_ASSESSED, FILE_NOT_ASSESSED)

RUN_OK, RUN_FAILED = "ok", "failed"


# --- tables --------------------------------------------------------------------------------------


class Batch(SQLModel, table=True):
    id: str = Field(default_factory=lambda: uuid4().hex, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow)
    status: str = Field(default=BATCH_QUEUED)
    file_count: int = 0


class Document(SQLModel, table=True):
    """Ingestion result for one file content (by hash), shared across batches."""

    sha256: str = Field(primary_key=True)
    readable: bool
    reason: str | None = None
    page_count: int = 0
    text: str = Field(default="", sa_column=Column(Text, nullable=False, default=""))
    pages: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    sections: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    unusual: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    hidden_chars_removed: int = 0
    invisible_chars: int = 0
    created_at: datetime = Field(default_factory=utcnow)


class BatchFile(SQLModel, table=True):
    """One uploaded file in one batch. File name kept exactly as uploaded."""

    id: int | None = Field(default=None, primary_key=True)
    batch_id: str = Field(foreign_key="batch.id", index=True)
    file_name: str
    sha256: str = Field(index=True)
    status: str = Field(default=FILE_QUEUED)
    reason: str | None = None  # set whenever status is not_assessed
    uploaded_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class ExtractionRun(SQLModel, table=True):
    """AI extraction cache and audit. Key: file hash + model + prompt version."""

    __table_args__ = (UniqueConstraint("sha256", "model", "prompt_version", name="uq_extraction_cache_key"),)

    id: int | None = Field(default=None, primary_key=True)
    sha256: str = Field(index=True)
    model: str
    prompt_version: str
    status: str  # ok | failed
    raw: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))  # AI output as returned
    facts: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))  # verified facts only
    dropped: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    error: str | None = None
    duration_ms: int = 0
    created_at: datetime = Field(default_factory=utcnow)


class CandidateScore(SQLModel, table=True):
    """Score snapshot for one assessed file, computed by app.core.scoring."""

    id: int | None = Field(default=None, primary_key=True)
    batch_file_id: int = Field(foreign_key="batchfile.id", unique=True, index=True)
    extraction_run_id: int | None = Field(default=None, foreign_key="extractionrun.id")
    candidate_name: str  # exactly as written
    family_name: str
    total: int  # hundredths
    both_gates_met: bool
    needs_review: bool
    score: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class Correction(SQLModel, table=True):
    """Reviewer corrections log (optional feature). Append-only."""

    id: int | None = Field(default=None, primary_key=True)
    batch_file_id: int = Field(foreign_key="batchfile.id", index=True)
    target: str  # e.g. "materials_invoicing", "degree_gate"
    old_value: str
    new_value: str
    reason: str
    reviewer: str
    old_total: int | None = None  # hundredths
    new_total: int | None = None
    created_at: datetime = Field(default_factory=utcnow)


QA_RUNNING, QA_DONE, QA_FAILED = "running", "done", "failed"


class QAAnswer(SQLModel, table=True):
    """One question asked in chat and its answer (read-only: never changes a score)."""

    id: str = Field(default_factory=lambda: uuid4().hex, primary_key=True)
    batch_id: str = Field(foreign_key="batch.id", index=True)
    candidate_id: int | None = Field(default=None, foreign_key="batchfile.id")
    question: str = Field(sa_column=Column(Text, nullable=False))
    status: str = Field(default=QA_RUNNING)
    kind: str | None = None
    progress_done: int = 0
    progress_total: int = 0
    result: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class QASearchCache(SQLModel, table=True):
    """Per-resume answer to a batch-search question, keyed by file hash + model + prompt + question."""

    __table_args__ = (UniqueConstraint("sha256", "model", "prompt_version", "question", name="uq_qa_search_key"),)

    id: int | None = Field(default=None, primary_key=True)
    sha256: str = Field(index=True)
    model: str
    prompt_version: str
    question: str  # normalised restated question
    result: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=utcnow)
