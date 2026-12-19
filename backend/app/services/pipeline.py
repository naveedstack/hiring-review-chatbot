"""Processing pipeline: ingest → (cache | AI extraction) → verify → score → save.

Lives outside `app/core` because it uses the database. One file's failure never stops the batch,
and a file that cannot be read or extracted is recorded with a reason — never scored as zero.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import threading
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from app.core import llm
from app.core.extract import extract_resume
from app.core.ingest import IngestResult, ingest_pdf
from app.core.names import family_name as derive_family
from app.core.ranking import NotAssessed, RankedRow, RankInput, build_ranking
from app.core.schemas import ResumeExtraction
from app.core.scoring import score_candidate
from app.core.verify import VerifiedResume, verify_extraction
from app.db import repo
from app.db.engine import Engine, session_scope
from app.db.models import FILE_ASSESSED, FILE_EXTRACTING, FILE_NOT_ASSESSED, FILE_READING, RUN_FAILED, RUN_OK

REASON_EXTRACTION_FAILED = "Could not be assessed: extraction failed"
REASON_QUOTA = "Could not be assessed yet: AI daily quota reached — will retry"


@dataclass
class FileOutcome:
    batch_file_id: int
    file_name: str
    assessed: bool
    reason: str | None = None
    total: int | None = None
    from_cache: bool = False


REVIEW_UNUSUAL_TEXT = "Unusual or hidden text found in the file – see the unusual-text list"
REVIEW_EMBEDDED = "Resume text contains instruction-like wording – ignored, human review"
REVIEW_NAME = "Candidate name not found verbatim in the resume – shown from the file name"
REVIEW_NOTHING_VERIFIED = ("The AI extraction returned nothing that could be verified in the resume – the 0.00 "
                           "is not a finding; re-run or check by hand")


def review_reasons(ingest: IngestResult, verified: VerifiedResume, score) -> list[str]:
    """Every reason a human should look at this candidate (PRD §7 "needs review")."""
    reasons = list(score.review_reasons)
    facts = verified.facts
    if not (facts.jobs or facts.education or facts.excel or facts.unattached_duties):
        reasons.insert(0, REVIEW_NOTHING_VERIFIED)
    if ingest.unusual:
        reasons.append(REVIEW_UNUSUAL_TEXT)
    if verified.embedded_instructions:
        reasons.append(REVIEW_EMBEDDED)
    if not verified.name_verified:
        reasons.append(REVIEW_NAME)
    # Evidence or dates the AI attached to a job other than the one they are written under (V17, V19).
    reasons += [item["review"] for item in verified.adjustments + verified.dropped if item.get("review")]
    return list(dict.fromkeys(reasons))


def _score_payload(verified: VerifiedResume, score, reasons: list[str]) -> dict[str, Any]:
    payload = repo.to_jsonable(score)
    payload["needs_review_reasons"] = reasons
    payload["candidate"] = {"name": verified.candidate_name, "name_verified": verified.name_verified,
                            "family_name": verified.family_name}
    payload["verification"] = {
        "verified_exact": verified.verified_exact,
        "verified_fuzzy": verified.verified_fuzzy,
        "dropped": verified.dropped,
        "adjustments": verified.adjustments,
        "embedded_instructions": verified.embedded_instructions,
    }
    payload["facts"] = repo.to_jsonable(verified.facts)
    return payload


def assess_document(engine: Engine, batch_file_id: int, ingest: IngestResult, client,
                    prompt_version: str) -> FileOutcome:
    """Extraction (cached by file hash + model + prompt version), verification, scoring, saving."""
    with session_scope(engine) as s:
        cached = repo.get_cached_extraction(s, ingest.sha256, client.model, prompt_version)
        cached_raw, run_id = (cached.raw, cached.id) if cached else (None, None)

    from_cache = cached_raw is not None
    if from_cache:
        extraction = ResumeExtraction.model_validate(cached_raw)
    else:
        with session_scope(engine) as s:
            repo.set_file_status(s, batch_file_id, FILE_EXTRACTING)
        try:
            out = extract_resume(ingest, client)
        except llm.QuotaExhausted as exc:
            with session_scope(engine) as s:
                repo.set_file_status(s, batch_file_id, FILE_NOT_ASSESSED, REASON_QUOTA)
            return FileOutcome(batch_file_id, ingest.file_name, False, REASON_QUOTA)
        except (llm.LLMError, ValueError) as exc:
            with session_scope(engine) as s:
                repo.save_extraction(s, sha256=ingest.sha256, model=client.model, prompt_version=prompt_version,
                                     status=RUN_FAILED, error=str(exc)[:2000])
                repo.set_file_status(s, batch_file_id, FILE_NOT_ASSESSED, REASON_EXTRACTION_FAILED)
            return FileOutcome(batch_file_id, ingest.file_name, False, REASON_EXTRACTION_FAILED)
        extraction = out.extraction
        cached_raw = out.raw

    # Verification always re-runs (cheap, deterministic), so verifier fixes apply to cached output.
    verified = verify_extraction(ingest, extraction)
    score = score_candidate(verified.facts)
    reasons = review_reasons(ingest, verified, score)

    with session_scope(engine) as s:
        if not from_cache:
            run = repo.save_extraction(
                s, sha256=ingest.sha256, model=client.model, prompt_version=prompt_version, status=RUN_OK,
                raw=cached_raw, facts=repo.to_jsonable(verified.facts), dropped=verified.dropped,
                duration_ms=out.duration_ms)
            run_id = run.id
        repo.save_score(
            s, batch_file_id=batch_file_id, extraction_run_id=run_id,
            candidate_name=verified.candidate_name, family_name=verified.family_name,
            total=score.total, both_gates_met=score.both_gates_met,
            needs_review=bool(reasons), score=_score_payload(verified, score, reasons))
        repo.set_file_status(s, batch_file_id, FILE_ASSESSED)
    return FileOutcome(batch_file_id, ingest.file_name, True, total=score.total, from_cache=from_cache)


# The same file uploaded twice is processed one copy at a time: the second copy then reuses the
# stored reading and the cached extraction instead of racing the first to save them.
_hash_locks: defaultdict[str, threading.Lock] = defaultdict(threading.Lock)
_hash_locks_guard = threading.Lock()


def _lock_for(data: bytes) -> threading.Lock:
    digest = hashlib.sha256(data).hexdigest()
    with _hash_locks_guard:
        return _hash_locks[digest]


def process_file(engine: Engine, batch_file_id: int, data: bytes, file_name: str, client,
                 prompt_version: str) -> FileOutcome:
    with _lock_for(data):
        return _process_file(engine, batch_file_id, data, file_name, client, prompt_version)


def _process_file(engine: Engine, batch_file_id: int, data: bytes, file_name: str, client,
                  prompt_version: str) -> FileOutcome:
    with session_scope(engine) as s:
        repo.set_file_status(s, batch_file_id, FILE_READING)
    ingest = ingest_pdf(data, file_name)
    with session_scope(engine) as s:
        repo.save_document(s, ingest)
        if not ingest.readable:
            repo.set_file_status(s, batch_file_id, FILE_NOT_ASSESSED, ingest.reason)
    if not ingest.readable:
        return FileOutcome(batch_file_id, file_name, False, ingest.reason)
    try:
        return assess_document(engine, batch_file_id, ingest, client, prompt_version)
    except Exception as exc:  # noqa: BLE001 - one file must never stop the batch
        reason = f"{REASON_EXTRACTION_FAILED} ({type(exc).__name__})"
        with session_scope(engine) as s:
            repo.set_file_status(s, batch_file_id, FILE_NOT_ASSESSED, reason)
        return FileOutcome(batch_file_id, file_name, False, reason)


def create_batch_with_files(engine: Engine, files: list[tuple[str, bytes]]) -> tuple[str, list[int]]:
    """Register uploaded files (name exactly as uploaded) and return the batch id and file ids."""
    with session_scope(engine) as s:
        batch = repo.create_batch(s, file_count=len(files))
        ids = [repo.add_batch_file(s, batch.id, name, hashlib.sha256(data).hexdigest()).id for name, data in files]
        return batch.id, ids


def process_batch(engine: Engine, batch_id: str, files: list[tuple[int, str, bytes]], client,
                  prompt_version: str, max_workers: int = 4, on_done=None) -> list[FileOutcome]:
    """Process every file; concurrency is bounded and the AI client applies its own rate limit."""
    outcomes: list[FileOutcome] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        futures = [pool.submit(process_file, engine, fid, data, name, client, prompt_version)
                   for fid, name, data in files]
        for future in concurrent.futures.as_completed(futures):
            outcome = future.result()
            outcomes.append(outcome)
            if on_done:
                on_done(outcome)
    with session_scope(engine) as s:
        repo.refresh_batch_status(s, batch_id)
    return outcomes


def batch_ranking(engine: Engine, batch_id: str) -> tuple[list[RankedRow], list[NotAssessed], dict[int, dict]]:
    """Ranked assessed candidates, the could-not-be-assessed list, and score payloads by file id."""
    with session_scope(engine) as s:
        scored = repo.list_scores(s, batch_id)
        not_assessed = repo.list_not_assessed(s, batch_id)
        items: list[RankInput | NotAssessed] = [
            RankInput(str(f.id), sc.candidate_name, sc.family_name or derive_family(sc.candidate_name),
                      f.file_name, sc.both_gates_met, sc.total)
            for f, sc in scored
        ]
        items += [NotAssessed(str(f.id), f.file_name, f.reason or "unknown") for f in not_assessed]
        payloads = {f.id: sc.score for f, sc in scored}
    ranked, na = build_ranking(items)
    return ranked, na, payloads
