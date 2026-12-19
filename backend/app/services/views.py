"""Read models for the API: batch status, ranking, unreadable files, candidate evidence.

Nothing here rates or scores. It only reads what the pipeline stored (decided by app.core) and
shapes it for display: points as "67.50", excerpts without invisible characters, duplicate
"considered" entries collapsed.
"""

from __future__ import annotations

import re
from typing import Any

from app.core import duplicates, export, rules
from app.core.scoring import format_points
from app.db import repo
from app.db.engine import Engine, session_scope
from app.db.models import FILE_ASSESSED, FILE_NOT_ASSESSED
from app.services.pipeline import batch_ranking
from app.services.runner import is_retryable

CRITERIA = ("materials_invoicing", "ar_follow_through", "payroll", "vendor_ap")
_INVISIBLE_RE = re.compile("[​‌‍⁠﻿­]")
_WS_RE = re.compile(r"\s+")


class NotFound(LookupError):
    pass


class NotReady(RuntimeError):
    pass


def clean_excerpt(text: str | None) -> str | None:
    """Display form of a verbatim excerpt: same words, invisible marks dropped, line breaks as spaces."""
    if text is None:
        return None
    return _WS_RE.sub(" ", _INVISIBLE_RE.sub("", text)).strip()


def _evidence(ref: dict | None) -> dict | None:
    if not ref:
        return None
    out = dict(ref)
    out["excerpt"] = clean_excerpt(ref.get("excerpt"))
    for key in ("employer", "title", "dates_as_written"):
        if out.get(key):
            out[key] = clean_excerpt(out[key])
    return out


def _tenure_display(t: dict) -> str:
    if t.get("status") == "unknown":
        return "unknown"
    lo, hi = t.get("months_min"), t.get("months_max")
    return f"{lo} months" if lo == hi else f"{lo}–{hi} months"


def _rating(c: dict) -> dict:
    return {"rating": c["rating"], "points": format_points(c["points"])}


def _require_batch(s, batch_id: str):
    batch = repo.get_batch(s, batch_id)
    if batch is None:
        raise NotFound(f"batch {batch_id} not found")
    return batch


# --- duplicates ----------------------------------------------------------------------------------

# Comparison keys by file hash. The same bytes always give the same text, so they are computed once.
_FINGERPRINTS: dict[str, duplicates.Fingerprint] = {}


def _fingerprints(s, sha256s: set[str]) -> dict[str, duplicates.Fingerprint]:
    missing = [sha for sha in sha256s if sha not in _FINGERPRINTS]
    for sha, text in repo.document_texts(s, missing).items():
        _FINGERPRINTS[sha] = duplicates.fingerprint(text)
    return {sha: _FINGERPRINTS.get(sha, duplicates.Fingerprint()) for sha in sha256s}


def _verified_name(payload: dict) -> str | None:
    """The candidate name, only if verification found it in the resume (otherwise it is the file name)."""
    candidate = payload.get("candidate", {})
    return candidate.get("name") if candidate.get("name_verified") else None


def batch_duplicates(engine: Engine, batch_id: str, payloads: dict[int, dict] | None = None) -> dict[int, list[dict]]:
    """For each file that has one: the other files in the batch that look like the same resume or
    the same person. A flag for the reviewer only; scores and ranks are never touched."""
    with session_scope(engine) as s:
        files = repo.list_batch_files(s, batch_id)
        if payloads is None:
            payloads = {f.id: sc.score for f, sc in repo.list_scores(s, batch_id)}
        prints = _fingerprints(s, {f.sha256 for f in files})
        entries = [duplicates.Entry(f.id, f.file_name, f.sha256, prints[f.sha256],
                                    _verified_name(payloads[f.id]) if f.id in payloads else None) for f in files]
    return {
        file_id: [{"candidate_id": m.other_id, "file_name": m.other_file_name, "kind": m.kind, "label": m.label,
                   "reason": m.reason} for m in matches]
        for file_id, matches in duplicates.find_duplicates(entries).items()
    }


# --- batches -------------------------------------------------------------------------------------


def batch_summary(s, batch) -> dict[str, Any]:
    counts = repo.batch_counts(s, batch.id)
    done = counts[FILE_ASSESSED] + counts[FILE_NOT_ASSESSED]
    return {
        "batch_id": batch.id,
        "created_at": batch.created_at.isoformat(),
        "status": batch.status,
        "complete": batch.status == "done",
        "total_files": counts["total"],
        "processed": done,
        "assessed": counts[FILE_ASSESSED],
        "not_assessed": counts[FILE_NOT_ASSESSED],
        "counts": counts,
        "evaluation_date": rules.EVALUATION_DATE.isoformat(),
    }


def list_batches(engine: Engine) -> list[dict[str, Any]]:
    with session_scope(engine) as s:
        return [batch_summary(s, b) for b in repo.list_batches(s)]


def batch_status(engine: Engine, batch_id: str) -> dict[str, Any]:
    with session_scope(engine) as s:
        _require_batch(s, batch_id)
    dups = batch_duplicates(engine, batch_id)
    with session_scope(engine) as s:
        batch = _require_batch(s, batch_id)
        out = batch_summary(s, batch)
        files = []
        for f in repo.list_batch_files(s, batch_id):
            doc = repo.get_document(s, f.sha256)
            sc = repo.get_score(s, f.id) if f.status == FILE_ASSESSED else None
            files.append({
                "candidate_id": f.id, "file_name": f.file_name, "status": f.status, "reason": f.reason,
                "page_count": doc.page_count if doc else None,
                "has_unusual_text": bool(doc and doc.unusual),
                "candidate_name": sc.candidate_name if sc else None,
                "total": format_points(sc.total) if sc else None,
                "group": (1 if sc.both_gates_met else 2) if sc else None,
                "needs_review": sc.needs_review if sc else None,
                "uploaded_at": f.uploaded_at.isoformat(),
                "duplicates": dups.get(f.id, []),
            })
        out["files"] = files
        return out


def unreadable(engine: Engine, batch_id: str) -> dict[str, Any]:
    """Files that could not be assessed, with reasons. They are never given a score or rank."""
    with session_scope(engine) as s:
        batch = _require_batch(s, batch_id)
        summary = batch_summary(s, batch)
    _, not_assessed, _ = batch_ranking(engine, batch_id)
    dups = batch_duplicates(engine, batch_id)
    with session_scope(engine) as s:
        uploaded = {f.id: f.uploaded_at.isoformat() for f in repo.list_batch_files(s, batch_id)}
    return {
        **{k: summary[k] for k in ("batch_id", "status", "complete", "total_files", "assessed", "not_assessed")},
        "files": [{"candidate_id": int(n.candidate_id), "file_name": n.file_name, "reason": n.reason,
                   "uploaded_at": uploaded.get(int(n.candidate_id)),
                   "duplicates": dups.get(int(n.candidate_id), [])} for n in not_assessed],
        "retryable": [int(n.candidate_id) for n in not_assessed if is_retryable(n.reason)],
    }


# --- ranking ---------------------------------------------------------------------------------------


def _ranking_row(r, payload: dict, dups: dict[int, list[dict]]) -> dict[str, Any]:
    return {
        "rank": r.rank,
        "group": r.group,
        "candidate_id": int(r.row.candidate_id),
        "name": r.row.name,
        "file_name": r.row.file_name,
        "materials_invoicing": _rating(payload["materials_invoicing"]),
        "ar_follow_through": _rating(payload["ar_follow_through"]),
        "ar_score": format_points(payload["ar_score"]),
        "payroll": _rating(payload["payroll"]),
        "vendor_ap": _rating(payload["vendor_ap"]),
        "degree_gate": payload["degree_gate"]["status"],
        "excel_gate": payload["excel_gate"]["status"],
        "both_gates_met": r.row.both_gates_met,
        "total": format_points(r.row.total),
        "needs_review": bool(payload.get("needs_review_reasons")),
        "review_reasons": payload.get("needs_review_reasons", []),
        # A flag only: a duplicate keeps its own row, score and rank (docs/ASSUMPTIONS.md DUP1).
        "duplicates": dups.get(int(r.row.candidate_id), []),
    }


def ranking(engine: Engine, batch_id: str) -> dict[str, Any]:
    with session_scope(engine) as s:
        summary = batch_summary(s, _require_batch(s, batch_id))
    ranked, _, payloads = batch_ranking(engine, batch_id)
    dups = batch_duplicates(engine, batch_id, payloads)
    return {
        **{k: summary[k] for k in ("batch_id", "status", "complete", "total_files", "assessed", "not_assessed")},
        "evaluation_date": rules.EVALUATION_DATE.isoformat(),
        "duplicate_files": len(dups),
        "rows": [_ranking_row(r, payloads[int(r.row.candidate_id)], dups) for r in ranked],
    }


def export_data(engine: Engine, batch_id: str) -> dict[str, Any]:
    """Everything the Excel export shows, for a finished batch: the ranking rows in rank order, each
    with its evidence, and the files that could not be assessed. Same values as the screens."""
    with session_scope(engine) as s:
        summary = batch_summary(s, _require_batch(s, batch_id))
    if not summary["complete"]:
        raise NotReady(f"Batch still processing ({summary['processed']} of {summary['total_files']} files done). "
                       "The export needs every resume.")
    ranked, not_assessed, payloads = batch_ranking(engine, batch_id)
    dups = batch_duplicates(engine, batch_id, payloads)
    candidates = []
    for r in ranked:
        payload = payloads[int(r.row.candidate_id)]
        candidates.append({
            **_ranking_row(r, payload, dups),
            "criteria": [_criterion(payload[c]) for c in CRITERIA],
            "gates": [_gate(payload["degree_gate"]), _gate(payload["excel_gate"])],
        })
    return {
        **{k: summary[k] for k in ("batch_id", "created_at", "evaluation_date", "total_files", "assessed", "not_assessed")},
        "candidates": candidates,
        "not_assessed_files": [{"file_name": n.file_name, "reason": n.reason,
                                "duplicates": dups.get(int(n.candidate_id), [])} for n in not_assessed],
    }


def export_workbook(engine: Engine, batch_id: str) -> tuple[str, bytes]:
    """File name and bytes of the Excel export (Ranking, Evidence, Scoring Rules tabs)."""
    data = export_data(engine, batch_id)
    return export.file_name(data), export.build_workbook(data)


# --- candidate detail -------------------------------------------------------------------------------


def _criterion(c: dict) -> dict[str, Any]:
    seen: set[tuple] = set()
    considered = []
    for item in c.get("considered", []):
        ev = _evidence(item.get("evidence"))
        key = (item.get("status"), ev and ev.get("excerpt"), ev and ev.get("job_index"))
        if key in seen:
            continue
        seen.add(key)
        considered.append({**item, "evidence": ev})
    return {
        "criterion": c["criterion"],
        "label": rules.CRITERION_LABELS[c["criterion"]],
        "rating": c["rating"],
        "points": format_points(c["points"]),
        "missing_facts": c.get("missing_facts", []),
        "explanation": c.get("explanation", ""),
        "evidence": _evidence(c.get("support")),
        "considered": considered,
    }


def _gate(g: dict) -> dict[str, Any]:
    return {**g, "support": [_evidence(e) for e in g.get("support", [])]}


def _reported_instructions(unusual: list[dict], embedded: list[dict]) -> list[dict]:
    """Instruction-like text the AI reported and the phrase list missed, as unusual-text entries.
    The excerpt was verified to be in the resume; it is shown, never followed."""
    shown = " ".join(clean_excerpt(u.get("excerpt")) or "" for u in unusual if u.get("kind") == "instruction_like")
    out = []
    for item in embedded:
        excerpt = clean_excerpt(item.get("excerpt"))
        if excerpt and excerpt not in shown and excerpt not in [o["excerpt"] for o in out]:
            out.append({"kind": "instruction_reported", "page": item.get("page"), "excerpt": excerpt})
    return out


def candidate_detail(engine: Engine, batch_id: str, candidate_id: int) -> dict[str, Any]:
    ranked, _, payloads = batch_ranking(engine, batch_id)
    dups = batch_duplicates(engine, batch_id, payloads).get(candidate_id, [])
    with session_scope(engine) as s:
        _require_batch(s, batch_id)
        f = repo.get_batch_file(s, candidate_id)
        if f is None or f.batch_id != batch_id:
            raise NotFound(f"candidate {candidate_id} not found in batch {batch_id}")
        doc = repo.get_document(s, f.sha256)
        unusual = list(doc.unusual) if doc else []
        base = {"candidate_id": f.id, "batch_id": batch_id, "file_name": f.file_name, "status": f.status,
                "unusual_text": unusual, "page_count": doc.page_count if doc else 0, "duplicates": dups}
        if f.status != FILE_ASSESSED:
            # Not assessed: reason only — never a score.
            return {**base, "assessed": False, "reason": f.reason}
        sc = repo.get_score(s, f.id)
        payload = dict(sc.score)
        corrections = [
            {"target": c.target, "old_value": c.old_value, "new_value": c.new_value, "reason": c.reason,
             "reviewer": c.reviewer, "created_at": c.created_at.isoformat()}
            for c in repo.list_corrections(s, f.id)
        ]

    place = next((r for r in ranked if int(r.row.candidate_id) == candidate_id), None)
    verification = payload.get("verification", {})
    facts = payload.get("facts", {})
    return {
        **base,
        "assessed": True,
        "name": payload["candidate"]["name"],
        "name_verified": payload["candidate"]["name_verified"],
        "family_name": payload["candidate"]["family_name"],
        "rank": place.rank if place else None,
        "group": place.group if place else None,
        "total": format_points(payload["total"]),
        "ar_score": format_points(payload["ar_score"]),
        "both_gates_met": payload["degree_gate"]["status"] == "Met" and payload["excel_gate"]["status"] == "Met",
        "needs_review": bool(payload.get("needs_review_reasons")),
        "review_reasons": payload.get("needs_review_reasons", []),
        "criteria": [_criterion(payload[c]) for c in CRITERIA],
        "gates": [_gate(payload["degree_gate"]), _gate(payload["excel_gate"])],
        "jobs": [
            {
                "job_index": j["job_index"],
                "employer": clean_excerpt(j.get("employer")),
                "title": clean_excerpt(j.get("title")),
                "dates_as_written": clean_excerpt(j.get("dates_as_written")),
                "calculated_tenure": _tenure_display(j["tenure"]),
                "months_min": j["tenure"].get("months_min"),
                "months_max": j["tenure"].get("months_max"),
                "tenure_status": j["tenure"].get("status"),
                "tenure_flags": j["tenure"].get("flags", []),
            }
            for j in payload.get("jobs", [])
        ],
        "education": facts.get("education", []),
        "excel": facts.get("excel", []),
        "embedded_instructions": verification.get("embedded_instructions", []),
        "unusual_text": unusual + _reported_instructions(unusual, verification.get("embedded_instructions", [])),
        "verification": {
            "verified_exact": verification.get("verified_exact", 0),
            "verified_fuzzy": verification.get("verified_fuzzy", 0),
            "dropped": verification.get("dropped", []),
            "adjustments": verification.get("adjustments", []),
        },
        "corrections": corrections,
    }
