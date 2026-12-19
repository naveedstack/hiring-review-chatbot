"""Q&A orchestration: loads a batch's stored data, runs app.core.qa, saves the answer.

Read-only with respect to scores. Answers run on a small thread pool; `ask` waits a little and
returns the finished answer, or a "running" record to poll (batch searches can take minutes on a
free AI tier because every matching resume gets its own isolated check).
"""

from __future__ import annotations

import concurrent.futures
import logging
import re
from typing import Any

from app.core import llm, qa
from app.db import repo
from app.db.engine import Engine, session_scope
from app.db.models import QA_DONE, QA_FAILED
from app.services.runner import BatchRunner

log = logging.getLogger(__name__)

# Checked in code before any AI call: the review never uses personal details (brief §5).
_PERSONAL_RE = re.compile(
    r"\b(age|how old|birth|born|gender|male|female|sex|pregnan\w*|nationalit\w*|"
    r"citizenship|ethnic\w*|race|racial|religio\w*|marital|married|photo\w*|picture|disabilit\w*|"
    r"visa)\b", re.I)


class NotFound(LookupError):
    pass


class BatchNotReady(RuntimeError):
    pass


def asks_personal_details(question: str) -> bool:
    return bool(_PERSONAL_RE.search(question))


class QAService:
    def __init__(self, engine: Engine, runner: BatchRunner, workers: int = 2):
        self.engine = engine
        self.runner = runner
        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=workers, thread_name_prefix="qa")
        self._futures: dict[str, concurrent.futures.Future] = {}

    # --- public -----------------------------------------------------------------------------

    def ask(self, batch_id: str, question: str, candidate_id: int | None = None, wait_seconds: float = 25) -> dict:
        question = question.strip()
        if not question:
            raise ValueError("Empty question")
        with session_scope(self.engine) as s:
            batch = repo.get_batch(s, batch_id)
            if batch is None:
                raise NotFound(f"batch {batch_id} not found")
            if candidate_id is not None:
                f = repo.get_batch_file(s, candidate_id)
                if f is None or f.batch_id != batch_id:
                    raise NotFound(f"candidate {candidate_id} not found in batch {batch_id}")
            elif batch.status != "done":
                counts = repo.batch_counts(s, batch_id)
                done = counts["assessed"] + counts["not_assessed"]
                raise BatchNotReady(f"Batch still processing ({done} of {counts['total']} files done). "
                                    "Batch questions need every resume.")
            answer_id = repo.create_answer(s, batch_id, question, candidate_id).id
        future = self._pool.submit(self._run, answer_id, batch_id, question, candidate_id)
        self._futures[answer_id] = future
        try:
            future.result(timeout=wait_seconds)
        except concurrent.futures.TimeoutError:
            pass
        return self.get(batch_id, answer_id)

    def get(self, batch_id: str, answer_id: str) -> dict:
        with session_scope(self.engine) as s:
            row = repo.get_answer(s, answer_id)
            if row is None or row.batch_id != batch_id:
                raise NotFound(f"answer {answer_id} not found")
            return self._view(row)

    def history(self, batch_id: str) -> list[dict]:
        with session_scope(self.engine) as s:
            if repo.get_batch(s, batch_id) is None:
                raise NotFound(f"batch {batch_id} not found")
            return [{"answer_id": r.id, "question": r.question, "candidate_id": r.candidate_id, "status": r.status,
                     "kind": r.kind, "created_at": r.created_at.isoformat()} for r in repo.list_answers(s, batch_id)]

    def wait(self, answer_id: str, timeout: float | None = None) -> None:
        f = self._futures.get(answer_id)
        if f is not None:
            f.result(timeout=timeout)

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)

    # --- internals --------------------------------------------------------------------------

    @staticmethod
    def _view(row) -> dict[str, Any]:
        out = {"answer_id": row.id, "batch_id": row.batch_id, "question": row.question,
               "candidate_id": row.candidate_id, "status": row.status, "kind": row.kind,
               "progress": {"done": row.progress_done, "total": row.progress_total}, "error": row.error}
        if row.result:
            out.update(row.result)
        return out

    def _load(self, batch_id: str) -> tuple[list[qa.CandidateRecord], list[qa.NotAssessedRecord], int]:
        with session_scope(self.engine) as s:
            records = []
            for f, sc in repo.list_scores(s, batch_id):
                ingest = repo.load_document(s, f.sha256, f.file_name)
                if ingest is None:
                    continue
                records.append(qa.CandidateRecord(f.id, sc.candidate_name, sc.family_name, f.file_name, ingest,
                                                  dict(sc.score)))
            not_assessed = [qa.NotAssessedRecord(f.id, f.file_name, f.reason or "unknown")
                            for f in repo.list_not_assessed(s, batch_id)]
            total = repo.batch_counts(s, batch_id)["total"]
        return records, not_assessed, total

    def _save(self, answer_id: str, answer: qa.Answer) -> None:
        with session_scope(self.engine) as s:
            repo.update_answer(s, answer_id, status=QA_DONE, kind=answer.kind, result=answer.as_dict())

    def _progress(self, answer_id: str, done: int, total: int) -> None:
        with session_scope(self.engine) as s:
            repo.update_answer(s, answer_id, progress_done=done, progress_total=total)

    def _run(self, answer_id: str, batch_id: str, question: str, candidate_id: int | None) -> None:
        try:
            self._save(answer_id, self._answer(answer_id, batch_id, question, candidate_id))
        except llm.QuotaExhausted:
            self._fail(answer_id, "The AI provider's daily quota is used up. Try again later.")
        except llm.LLMError as exc:
            self._fail(answer_id, f"The AI provider failed: {exc}"[:500])
        except Exception as exc:  # noqa: BLE001
            log.exception("Q&A %s failed", answer_id)
            self._fail(answer_id, f"Internal error ({type(exc).__name__})")

    def _fail(self, answer_id: str, message: str) -> None:
        with session_scope(self.engine) as s:
            repo.update_answer(s, answer_id, status=QA_FAILED, error=message)

    def _answer(self, answer_id: str, batch_id: str, question: str, candidate_id: int | None) -> qa.Answer:
        records, not_assessed, total = self._load(batch_id)
        header = qa.batch_header(total, len(records), len(not_assessed))
        if asks_personal_details(question):
            return qa.Answer("refused", [qa.Claim(qa.PERSONAL_DETAILS_REFUSAL, qa.NOT_FOUND, section=None)],
                             header=None if candidate_id else header)
        client = self.runner.client()

        if candidate_id is not None:
            return self._candidate_answer(client, candidate_id, records, not_assessed, question)

        route = qa.route_question(client, question)
        if route.kind == "candidate":
            typed = route.candidate_name or ""
            m = qa.match_candidate(typed, records, not_assessed)
            if m.match is not None:
                return self._candidate_answer(client, m.match.candidate_id, records, not_assessed, question)
            if m.options:
                return qa.Answer("clarify", [], clarification={
                    "message": f"More than one candidate could match {typed!r}. Which one did you mean?",
                    "options": [{"candidate_id": o.candidate_id, "name": getattr(o, "name", None),
                                 "file_name": o.file_name} for o in m.options]})
            return qa.Answer("candidate", [qa.Claim(f"No candidate named {typed!r} was found in this batch.",
                                                    qa.NOT_FOUND, section=qa.ALL_SECTIONS)], header=header)

        if route.kind == "batch_facts" and route.filter is not None and not qa._empty(route.filter):
            return qa.answer_batch_facts(route.filter, records, not_assessed, total)

        restated = route.restated_question or question
        if restated.strip() == "PERSONAL_DETAILS":
            return qa.Answer("refused", [qa.Claim(qa.PERSONAL_DETAILS_REFUSAL, qa.NOT_FOUND, section=None)],
                             header=header)
        return self._batch_search(answer_id, client, records, not_assessed, total, restated,
                                  [t for t in (route.search_terms or []) if t.strip()])

    def _candidate_answer(self, client, candidate_id: int, records, not_assessed, question: str) -> qa.Answer:
        rec = next((r for r in records if r.candidate_id == candidate_id), None)
        if rec is not None:
            return qa.answer_candidate(client, rec, question)
        na = next((n for n in not_assessed if n.candidate_id == candidate_id), None)
        if na is not None:
            return qa.answer_not_assessed(na)
        raise NotFound(f"candidate {candidate_id} has not been processed yet")

    def _batch_search(self, answer_id: str, client, records, not_assessed, total: int, restated: str,
                      terms: list[str]) -> qa.Answer:
        key = qa.normalize_question(restated)
        claims: list[qa.Claim] = []
        to_check: list[tuple[qa.CandidateRecord, list[str]]] = []
        for rec in records:  # every assessed resume
            hits = qa.term_hits(rec, terms) if terms else []
            if terms and not hits:
                claims.append(qa.search_claim(rec, None, terms))  # no mention: no AI call needed
            else:
                to_check.append((rec, hits))
        self._progress(answer_id, 0, len(to_check))

        def check(item):
            rec, hits = item
            with session_scope(self.engine) as s:
                cached = repo.get_search_cache(s, rec.ingest.sha256, client.model, qa.QA_PROMPT_ID, key)
            if cached is not None:
                return qa.search_claim(rec, qa.SearchOut.model_validate(cached), hits)
            try:
                out = qa.check_one(client, rec, restated)
            except llm.QuotaExhausted:
                return qa.search_claim(rec, None, hits or ["the question"], error="AI daily quota reached")
            except llm.LLMError as exc:
                return qa.search_claim(rec, None, hits or ["the question"], error=type(exc).__name__)
            try:
                with session_scope(self.engine) as s:
                    repo.save_search_cache(s, rec.ingest.sha256, client.model, qa.QA_PROMPT_ID, key,
                                           out.model_dump())
            except Exception:  # noqa: BLE001 - a duplicate file saved it first; the answer stands
                pass
            return qa.search_claim(rec, out, hits)

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, self.runner.file_workers)) as pool:
            for i, claim in enumerate(pool.map(check, to_check), start=1):
                claims.append(claim)
                if i % 5 == 0 or i == len(to_check):
                    self._progress(answer_id, i, len(to_check))
        return qa.assemble_batch_search(claims, records, not_assessed, total, terms)
