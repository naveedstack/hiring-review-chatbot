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
# Each pattern names a personal detail of a person. Words that are also accounting or
# business terms (Visa payments, race to close, male and female apparel, parent company,
# aged receivables, a children's hospital) are matched only where they describe a person.
_PERSON = r"(?:candidates?|applicants?|people|person|persons|employees?|individuals?|ones?|workers?)"
_NOT_ABOUT_A_PERSON = (r"(?![^?.,]*\b(?:degree|diploma|education|certif\w*|experience|school|university|college|"
                       r"employer|job|role|quote|excerpt|evidence|score|rating|points?|data)\b)")
_PERSONAL_PATTERNS = (
    # age
    r"\bage\b", r"\bhow\s+old\b", r"\byears?\s+old\b", r"\bbirth\w*", r"\bborn\b", r"\bd\.?o\.?b\b",
    r"\b(?:oldest|youngest|eldest)\b(?!\s+(?:job|role|position|employment|employer|experience|entry|record|"
    r"invoice|degree|date))",
    r"\b(?:older|younger)\b(?!\s+than\s+\d+\s*(?:months?|days?|weeks?)\b)",
    r"\bold\s+(?:is|are|was|were)\b", r"\belderly\b", r"\bretire\w*\s+age\b",
    # gender, sex, pronouns
    r"\bgender\w*", r"\bsex\b", r"\bsexual\w*", r"\bpronouns?\b",
    rf"\b(?:male|female)s?\b(?=\s+{_PERSON}\b|\s+or\b|\s*[?.,!]|\s*$)",
    r"\b(?:wom[ae]n|m[ae]n|lad(?:y|ies)|girls?|boys?|guys?|gentlem[ae]n)\b(?![-'’])",
    r"\bhe\s+or\s+she\b", r"\bhe\s*/\s*she\b", r"\btransgender\b", r"\bnon-?binary\b", r"\blgbt\w*", r"\bgay\b",
    r"\blesbian\b",
    # nationality, origin, immigration
    r"\bnationalit\w*", r"\bcitizen\w*", r"\bimmigra\w*", r"\bforeigners?\b", r"\bexpat\w*",
    r"\bcountry\s+of\s+(?:origin|birth)\b", r"\bhome\s+country\b", r"\bnative\s+(?:country|language|speaker)s?\b",
    r"\bmother\s+tongue\b",
    rf"\bwhere\s+(?:is|are|was|were)\s+{_NOT_ABOUT_A_PERSON}[^?.,]{{0,50}}\bfrom\b",
    rf"\bwhere\s+(?:do|does|did)\s+{_NOT_ABOUT_A_PERSON}[^?.,]{{0,50}}\bcome\s+from\b",
    r"\bvisa\s+(?:status|sponsor\w*|requirements?|holders?)\b",
    r"\b(?:work|student|residen\w+|needs?|requires?|on|has|have|holds?)\s+(?:an?\s+)?visa\b",
    r"\bh-?1-?b\b", r"\bgreen\s+card\b", r"\bwork\s+(?:permit|authori[sz]ation)\b", r"\bsponsorship\b",
    # race, ethnicity
    r"\bethnic\w*", r"\brace\b(?![-\s]+to\b)", r"\bracial\w*", r"\bskin\s+colou?r\b", r"\bcaste\b",
    rf"\b(?:black|white|asian|hispanic|latin[oax]|arab|african|caucasian)\s+{_PERSON}\b",
    # religion
    r"\breligio\w*", r"\bmuslims?\b", r"\bislam\b", r"\bjew(?:s|ish)?\b", r"\bhindus?\b", r"\bsikhs?\b",
    r"\bbuddhis\w*", r"\batheis\w*", r"\bchristianity\b", r"\b(?:christians|catholics)\b",
    r"\ba\s+(?:christian|catholic)\b", r"\b(?:christian|catholic)(?=\s+or\b|\s*[?.!]|\s*$)", r"\bhijab\b",
    # marital and family status
    r"\bmarital\b", r"\bmarried\b", r"\bdivorced?\b", r"\bwidow\w*", r"\bspouses?\b", r"\bhusbands?\b",
    r"\bwi(?:fe|ves)\b", r"\bsingle\b(?=\s+or\b|\s*[?.,!]|\s*$|\s+(?:mom|mother|father|dad|parent)s?\b)",
    r"\bkids\b", r"\b(?:have|has|having|with|any|no)\s+(?:a\s+|any\s+)?(?:kid|child|children)\b(?!['’]s)",
    r"\bpregnan\w*", r"\bmaternity\b", r"\bpaternity\b", r"\bfamily\s+(?:status|situation)\b",
    # health
    r"\bdisabilit\w*", r"\bhandicap\w*", r"\b(?:medical|health)\s+(?:condition|issue|problem|histor)\w*",
    r"\bmental\s+health\b",
    # photo and appearance
    r"\b(?:photos?|photographs?|headshots?|selfies?)\b(?!\s+(?:editing|shoot|studio|lab|booth))",
    rf"\bpictures?\s+of\b", rf"\b(?:his|her|their|profile|{_PERSON}['’]?s?)\s+pictures?\b",
    r"\blooks?\s+like\b", r"\battractive\b", r"\bgood[-\s]looking\b", r"\bappearance\b",
    # home address
    r"\b(?:home|street|mailing|residential)\s+address\b", rf"\b(?:his|her|their|{_PERSON}['’]?s?)\s+address\b",
    r"\bwhere\b[^?.,]{0,50}\b(?:lives?|living|resides?)\b",
)
_PERSONAL_RE = re.compile("|".join(_PERSONAL_PATTERNS), re.I)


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
                                  [t for t in (route.search_terms or []) if t.strip()], question)

    def _candidate_answer(self, client, candidate_id: int, records, not_assessed, question: str) -> qa.Answer:
        rec = next((r for r in records if r.candidate_id == candidate_id), None)
        if rec is not None:
            return qa.answer_candidate(client, rec, question)
        na = next((n for n in not_assessed if n.candidate_id == candidate_id), None)
        if na is not None:
            return qa.answer_not_assessed(na)
        raise NotFound(f"candidate {candidate_id} has not been processed yet")

    def _batch_search(self, answer_id: str, client, records, not_assessed, total: int, restated: str,
                      terms: list[str], question: str = "") -> qa.Answer:
        key = qa.normalize_question(restated)
        asked = f"{question} {restated}"  # words the reviewer used may appear in an answer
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
                return qa.search_claim(rec, qa.SearchOut.model_validate(cached), hits, question=asked)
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
            return qa.search_claim(rec, out, hits, question=asked)

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, self.runner.file_workers)) as pool:
            for i, claim in enumerate(pool.map(check, to_check), start=1):
                claims.append(claim)
                if i % 5 == 0 or i == len(to_check):
                    self._progress(answer_id, i, len(to_check))
        return qa.assemble_batch_search(claims, records, not_assessed, total, terms)
