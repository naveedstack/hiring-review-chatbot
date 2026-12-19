"""All reads and writes. The rest of the app calls these functions and never touches SQLModel.

Converts between core data objects (IngestResult, CandidateScore…) and table rows.
"""

from __future__ import annotations

import dataclasses
from collections import Counter
from typing import Any

from sqlmodel import Session, select

from app.core.ingest import IngestResult, PageSpan, UnusualText
from app.core.sections import Section
from app.db.models import (
    BATCH_DONE,
    BATCH_PROCESSING,
    FILE_ASSESSED,
    FILE_EXTRACTING,
    FILE_NOT_ASSESSED,
    FILE_QUEUED,
    FILE_READING,
    FILE_STATUSES,
    RUN_FAILED,
    RUN_OK,
    Batch,
    BatchFile,
    CandidateScore,
    Correction,
    Document,
    ExtractionRun,
    QAAnswer,
    QASearchCache,
    utcnow,
)


def to_jsonable(obj: Any) -> Any:
    """Dataclasses (incl. nested, frozen) → plain dicts/lists for JSON columns."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: to_jsonable(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(x) for x in obj]
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    return obj


# --- batches and files ---------------------------------------------------------------------------


def create_batch(session: Session, file_count: int = 0) -> Batch:
    batch = Batch(file_count=file_count)
    session.add(batch)
    session.flush()
    return batch


def get_batch(session: Session, batch_id: str) -> Batch | None:
    return session.get(Batch, batch_id)


def add_batch_file(session: Session, batch_id: str, file_name: str, sha256: str) -> BatchFile:
    row = BatchFile(batch_id=batch_id, file_name=file_name, sha256=sha256)
    session.add(row)
    session.flush()
    return row


def get_batch_file(session: Session, file_id: int) -> BatchFile | None:
    return session.get(BatchFile, file_id)


def list_batch_files(session: Session, batch_id: str) -> list[BatchFile]:
    stmt = select(BatchFile).where(BatchFile.batch_id == batch_id).order_by(BatchFile.id)
    return list(session.exec(stmt))


def set_file_status(session: Session, file_id: int, status: str, reason: str | None = None) -> BatchFile:
    if status not in FILE_STATUSES:
        raise ValueError(f"unknown file status {status!r}")
    if status == FILE_NOT_ASSESSED and not reason:
        raise ValueError("a file that could not be assessed must have a reason")
    row = session.get(BatchFile, file_id)
    if row is None:
        raise KeyError(file_id)
    row.status = status
    row.reason = reason if status == FILE_NOT_ASSESSED else None
    row.updated_at = utcnow()
    session.add(row)
    session.flush()
    return row


def batch_counts(session: Session, batch_id: str) -> dict[str, int]:
    """Count of files per status, plus "total"."""
    counts = Counter(f.status for f in list_batch_files(session, batch_id))
    result = {s: counts.get(s, 0) for s in FILE_STATUSES}
    result["total"] = sum(counts.values())
    return result


def refresh_batch_status(session: Session, batch_id: str) -> Batch:
    """Batch is done when every file is assessed or not assessed."""
    batch = session.get(Batch, batch_id)
    if batch is None:
        raise KeyError(batch_id)
    counts = batch_counts(session, batch_id)
    finished = counts[FILE_ASSESSED] + counts[FILE_NOT_ASSESSED]
    batch.status = BATCH_DONE if counts["total"] and finished == counts["total"] else BATCH_PROCESSING
    session.add(batch)
    session.flush()
    return batch


def list_batches(session: Session, limit: int = 50) -> list[Batch]:
    stmt = select(Batch).order_by(Batch.created_at.desc()).limit(limit)
    return list(session.exec(stmt))


def mark_interrupted(session: Session, reason: str) -> list[str]:
    """Files left mid-processing by a server restart become not-assessed, with a reason.

    Returns the affected batch ids (their status is refreshed)."""
    unfinished = (FILE_QUEUED, FILE_READING, FILE_EXTRACTING)
    rows = list(session.exec(select(BatchFile).where(BatchFile.status.in_(unfinished))))
    for row in rows:
        set_file_status(session, row.id, FILE_NOT_ASSESSED, reason)
    batch_ids = sorted({r.batch_id for r in rows})
    for bid in batch_ids:
        refresh_batch_status(session, bid)
    return batch_ids


def get_document(session: Session, sha256: str) -> Document | None:
    return session.get(Document, sha256)


def document_texts(session: Session, sha256s: list[str]) -> dict[str, str]:
    """Visible text of each ingested file, by hash (hashes with no document yet are left out)."""
    if not sha256s:
        return {}
    stmt = select(Document.sha256, Document.text).where(Document.sha256.in_(sha256s))  # type: ignore[attr-defined]
    return {sha: text for sha, text in session.exec(stmt)}


def list_not_assessed(session: Session, batch_id: str) -> list[BatchFile]:
    return [f for f in list_batch_files(session, batch_id) if f.status == FILE_NOT_ASSESSED]


# --- documents (ingestion results, shared by hash) -----------------------------------------------


def save_document(session: Session, result: IngestResult) -> Document:
    doc = session.get(Document, result.sha256) or Document(sha256=result.sha256, readable=result.readable)
    doc.readable = result.readable
    doc.reason = result.reason
    doc.page_count = result.page_count
    doc.text = result.text
    doc.pages = to_jsonable(result.pages)
    doc.sections = to_jsonable(result.sections)
    doc.unusual = to_jsonable(result.unusual)
    doc.hidden_chars_removed = result.hidden_chars_removed
    doc.invisible_chars = result.invisible_chars
    session.add(doc)
    session.flush()
    return doc


def load_document(session: Session, sha256: str, file_name: str) -> IngestResult | None:
    """The stored ingestion result, with the file name of this upload."""
    doc = session.get(Document, sha256)
    if doc is None:
        return None
    return IngestResult(
        file_name=file_name,
        sha256=doc.sha256,
        readable=doc.readable,
        reason=doc.reason,
        page_count=doc.page_count,
        text=doc.text,
        pages=[PageSpan(**p) for p in doc.pages],
        sections=[Section(**s) for s in doc.sections],
        unusual=[UnusualText(**u) for u in doc.unusual],
        hidden_chars_removed=doc.hidden_chars_removed,
        invisible_chars=doc.invisible_chars,
    )


# --- extraction cache ------------------------------------------------------------------------------


def get_cached_extraction(session: Session, sha256: str, model: str, prompt_version: str) -> ExtractionRun | None:
    """A successful run for this exact file + model + prompt version. Failed runs are never served."""
    stmt = select(ExtractionRun).where(
        ExtractionRun.sha256 == sha256,
        ExtractionRun.model == model,
        ExtractionRun.prompt_version == prompt_version,
        ExtractionRun.status == RUN_OK,
    )
    return session.exec(stmt).first()


def save_extraction(
    session: Session,
    *,
    sha256: str,
    model: str,
    prompt_version: str,
    status: str,
    raw: dict | None = None,
    facts: dict | None = None,
    dropped: list[dict] | None = None,
    error: str | None = None,
    duration_ms: int = 0,
) -> ExtractionRun:
    """Insert or replace the run for this cache key (a retry overwrites an earlier failure)."""
    if status not in (RUN_OK, RUN_FAILED):
        raise ValueError(f"unknown run status {status!r}")
    stmt = select(ExtractionRun).where(
        ExtractionRun.sha256 == sha256,
        ExtractionRun.model == model,
        ExtractionRun.prompt_version == prompt_version,
    )
    run = session.exec(stmt).first() or ExtractionRun(
        sha256=sha256, model=model, prompt_version=prompt_version, status=status
    )
    run.status = status
    run.raw = raw
    run.facts = facts
    run.dropped = dropped or []
    run.error = error
    run.duration_ms = duration_ms
    run.created_at = utcnow()
    session.add(run)
    session.flush()
    return run


# --- scores ------------------------------------------------------------------------------------------


def save_score(
    session: Session,
    *,
    batch_file_id: int,
    candidate_name: str,
    family_name: str,
    total: int,
    both_gates_met: bool,
    needs_review: bool,
    score: dict,
    extraction_run_id: int | None = None,
) -> CandidateScore:
    stmt = select(CandidateScore).where(CandidateScore.batch_file_id == batch_file_id)
    row = session.exec(stmt).first() or CandidateScore(
        batch_file_id=batch_file_id, candidate_name=candidate_name, family_name=family_name,
        total=total, both_gates_met=both_gates_met, needs_review=needs_review,
    )
    row.extraction_run_id = extraction_run_id
    row.candidate_name = candidate_name
    row.family_name = family_name
    row.total = total
    row.both_gates_met = both_gates_met
    row.needs_review = needs_review
    row.score = score
    row.updated_at = utcnow()
    session.add(row)
    session.flush()
    return row


def get_score(session: Session, batch_file_id: int) -> CandidateScore | None:
    stmt = select(CandidateScore).where(CandidateScore.batch_file_id == batch_file_id)
    return session.exec(stmt).first()


def list_scores(session: Session, batch_id: str) -> list[tuple[BatchFile, CandidateScore]]:
    """Every assessed file in the batch with its score (ranking is done by app.core.ranking)."""
    stmt = (
        select(BatchFile, CandidateScore)
        .join(CandidateScore, CandidateScore.batch_file_id == BatchFile.id)
        .where(BatchFile.batch_id == batch_id, BatchFile.status == FILE_ASSESSED)
        .order_by(BatchFile.id)
    )
    return [(f, s) for f, s in session.exec(stmt)]


# --- corrections log (optional feature) ---------------------------------------------------------------


def add_correction(
    session: Session,
    *,
    batch_file_id: int,
    target: str,
    old_value: str,
    new_value: str,
    reason: str,
    reviewer: str,
    old_total: int | None = None,
    new_total: int | None = None,
) -> Correction:
    if not reason.strip():
        raise ValueError("a correction needs a reason")
    row = Correction(batch_file_id=batch_file_id, target=target, old_value=old_value, new_value=new_value,
                     reason=reason, reviewer=reviewer, old_total=old_total, new_total=new_total)
    session.add(row)
    session.flush()
    return row


def list_corrections(session: Session, batch_file_id: int) -> list[Correction]:
    stmt = select(Correction).where(Correction.batch_file_id == batch_file_id).order_by(Correction.id)
    return list(session.exec(stmt))


# --- Q&A (read-only with respect to scores) -----------------------------------------------------------


def create_answer(session: Session, batch_id: str, question: str, candidate_id: int | None = None) -> QAAnswer:
    row = QAAnswer(batch_id=batch_id, question=question, candidate_id=candidate_id)
    session.add(row)
    session.flush()
    return row


def get_answer(session: Session, answer_id: str) -> QAAnswer | None:
    return session.get(QAAnswer, answer_id)


def update_answer(session: Session, answer_id: str, **fields: Any) -> QAAnswer:
    row = session.get(QAAnswer, answer_id)
    if row is None:
        raise KeyError(answer_id)
    for k, v in fields.items():
        setattr(row, k, v)
    row.updated_at = utcnow()
    session.add(row)
    session.flush()
    return row


def list_answers(session: Session, batch_id: str, limit: int = 50) -> list[QAAnswer]:
    stmt = select(QAAnswer).where(QAAnswer.batch_id == batch_id).order_by(QAAnswer.created_at.desc()).limit(limit)
    return list(session.exec(stmt))


def get_search_cache(session: Session, sha256: str, model: str, prompt_version: str, question: str) -> dict | None:
    stmt = select(QASearchCache).where(QASearchCache.sha256 == sha256, QASearchCache.model == model,
                                       QASearchCache.prompt_version == prompt_version,
                                       QASearchCache.question == question)
    row = session.exec(stmt).first()
    return row.result if row else None


def save_search_cache(session: Session, sha256: str, model: str, prompt_version: str, question: str,
                      result: dict) -> None:
    if get_search_cache(session, sha256, model, prompt_version, question) is None:
        session.add(QASearchCache(sha256=sha256, model=model, prompt_version=prompt_version, question=question,
                                  result=result))
        session.flush()
