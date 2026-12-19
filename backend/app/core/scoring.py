"""Criterion ratings, points, gates and totals — pure functions, no LLM imports.

Input is plain, already-verified facts (every excerpt has been checked against the resume text
before it gets here). Output is ratings, points, gate statuses and template-built explanations.
Section references (§) point to the Scoring Rules; ids (R1, G4…) to `docs/ASSUMPTIONS.md`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Literal

from app.core import rules
from app.core.dates import find_dates, Tenure, education_in_progress, tenure_from_texts
from app.core.rules import (
    AccountSide,
    DegreeLevel,
    DegreeStatus,
    DutyCategory,
    ExcelTechnique,
    GateStatus,
    InvoiceSubject,
    Involvement,
    Rating,
    SourceSectionType,
)

# =============================================================================================
# Input: verified facts
# =============================================================================================


@dataclass(frozen=True)
class DutyFact:
    category: DutyCategory
    involvement: Involvement
    source_section_type: SourceSectionType
    excerpt: str
    invoice_subject: InvoiceSubject | None = None
    account_side: AccountSide | None = None
    section: str | None = None
    page: int | None = None


@dataclass(frozen=True)
class JobFact:
    employer: str | None
    title: str | None
    start_text: str | None
    end_text: str | None
    date_excerpt: str | None = None
    duties: tuple[DutyFact, ...] = ()
    section: str | None = None
    page: int | None = None


@dataclass(frozen=True)
class EducationFact:
    degree_text: str
    level: DegreeLevel
    major_text: str | None = None
    concentration_text: str | None = None
    minor_text: str | None = None
    status: DegreeStatus = "unknown"
    date_text: str | None = None
    excerpt: str = ""
    section: str | None = None
    page: int | None = None


@dataclass(frozen=True)
class ExcelFact:
    technique: ExcelTechnique
    excerpt: str
    section: str | None = None
    page: int | None = None


@dataclass(frozen=True)
class CandidateFacts:
    jobs: tuple[JobFact, ...] = ()
    education: tuple[EducationFact, ...] = ()
    excel: tuple[ExcelFact, ...] = ()
    # Duties found outside any job entry (Skills, Summary…). Never scored (assumption E1).
    unattached_duties: tuple[DutyFact, ...] = ()


def facts_from_dict(data: dict) -> CandidateFacts:
    """Rebuild verified facts stored as JSON (e.g. to re-score after a correction)."""
    def duties(items) -> tuple[DutyFact, ...]:
        return tuple(DutyFact(**d) for d in items or ())

    return CandidateFacts(
        jobs=tuple(JobFact(**{**j, "duties": duties(j.get("duties"))}) for j in data.get("jobs", ())),
        education=tuple(EducationFact(**e) for e in data.get("education", ())),
        excel=tuple(ExcelFact(**x) for x in data.get("excel", ())),
        unattached_duties=duties(data.get("unattached_duties")),
    )


# =============================================================================================
# Output
# =============================================================================================


@dataclass(frozen=True)
class EvidenceRef:
    excerpt: str
    section: str | None
    page: int | None
    job_index: int | None = None
    employer: str | None = None
    title: str | None = None
    dates_as_written: str | None = None
    calculated_tenure: str | None = None


ConsideredStatus = Literal["excluded_by_tenure", "tenure_uncertain", "not_tied_to_job", "does_not_qualify"]


@dataclass(frozen=True)
class Considered:
    """Evidence that was looked at but earns no points, with the reason."""

    status: ConsideredStatus
    would_rate: Rating
    reason: str
    evidence: EvidenceRef


@dataclass(frozen=True)
class CriterionResult:
    criterion: str
    rating: Rating
    points: int  # hundredths
    missing_facts: tuple[str, ...]
    support: EvidenceRef | None
    considered: tuple[Considered, ...]
    explanation: str


@dataclass(frozen=True)
class GateResult:
    gate: str
    status: GateStatus
    reason: str
    support: tuple[EvidenceRef, ...] = ()
    flags: tuple[str, ...] = ()
    met_only_by_assumption_g5: bool = False


@dataclass(frozen=True)
class JobTenure:
    job_index: int
    employer: str | None
    title: str | None
    dates_as_written: str | None
    tenure: Tenure


@dataclass(frozen=True)
class CandidateScore:
    materials_invoicing: CriterionResult
    ar_follow_through: CriterionResult
    payroll: CriterionResult
    vendor_ap: CriterionResult
    ar_score: int  # hundredths
    total: int  # hundredths
    degree_gate: GateResult
    excel_gate: GateResult
    jobs: tuple[JobTenure, ...]
    review_reasons: tuple[str, ...] = field(default=())

    @property
    def both_gates_met(self) -> bool:
        return self.degree_gate.status == "Met" and self.excel_gate.status == "Met"

    @property
    def needs_review(self) -> bool:
        return bool(self.review_reasons)


def format_points(hundredths: int) -> str:
    """67.50, 100.00, 0.00 — always two decimals (Rules §6)."""
    if hundredths < 0:
        raise ValueError("points are never negative")
    return f"{hundredths // 100}.{hundredths % 100:02d}"


# =============================================================================================
# Per-duty ratings. Each returns None if the duty is irrelevant to the criterion, otherwise
# (rating, missing facts, note-for-No).
# =============================================================================================

DutyRating = tuple[Rating, tuple[str, ...], str | None]


def rate_invoicing(d: DutyFact) -> DutyRating | None:
    """Customer materials invoicing (§1; assumption R1)."""
    if d.category != "customer_invoicing":
        return None
    subject = d.invoice_subject or "unclear"
    if subject in rules.NON_MATERIALS_SUBJECTS:
        return ("No", (), rules.NOTE_NON_MATERIALS)
    if d.involvement == "oversight":
        return ("No", (), rules.NOTE_INVOICING_OVERSIGHT)
    missing: list[str] = []
    if subject == "unclear":
        missing.append(rules.MISSING_MATERIALS)
    if d.involvement == "unclear":
        missing.append(rules.MISSING_PERSONAL_INVOICING)
    return ("Maybe" if missing else "Yes", tuple(missing), None)


def rate_ar(d: DutyFact) -> DutyRating | None:
    """AR follow-through: customer-account reconciliation, cash application or collections (§1)."""
    if d.category in ("cash_application", "collections"):
        if d.involvement == "personal":
            return ("Yes", (), None)
        return ("Maybe", (rules.MISSING_AR_HANDS_ON,), None)
    if d.category == "customer_account_reconciliation":
        side = d.account_side or "unclear"
        if side == "vendor":
            return ("No", (), rules.NOTE_VENDOR_RECONCILIATION)
        missing: list[str] = []
        if side == "unclear":
            missing.append(rules.MISSING_CUSTOMER_SIDE)
        if d.involvement != "personal":
            missing.append(rules.MISSING_AR_HANDS_ON)
        return ("Maybe" if missing else "Yes", tuple(missing), None)
    # gl_or_bank_reconciliation and vendor_ap never count as AR.
    return None


def rate_payroll(d: DutyFact) -> DutyRating | None:
    """Payroll (§1): oversight or adjacent duties may be Maybe."""
    if d.category == "payroll_processing":
        if d.involvement == "personal":
            return ("Yes", (), None)
        return ("Maybe", (rules.MISSING_PAYROLL_HANDS_ON,), None)
    if d.category == "payroll_adjacent":
        return ("Maybe", (rules.MISSING_PAYROLL_HANDS_ON,), None)
    return None


def rate_vendor_ap(d: DutyFact) -> DutyRating | None:
    """Vendor AP, displayed only (§2; assumption R5). Review and approval count as Yes."""
    if d.category != "vendor_ap":
        return None
    if d.involvement == "unclear":
        return ("Maybe", (rules.MISSING_AP_INVOLVEMENT,), None)
    return ("Yes", (), None)


RATERS: dict[str, Callable[[DutyFact], DutyRating | None]] = {
    "materials_invoicing": rate_invoicing,
    "ar_follow_through": rate_ar,
    "payroll": rate_payroll,
    "vendor_ap": rate_vendor_ap,
}

# =============================================================================================
# Combining evidence across jobs (§4, §5)
# =============================================================================================


def _dates_as_written(job: JobFact) -> str | None:
    if job.date_excerpt:
        return job.date_excerpt
    parts = [p for p in (job.start_text, job.end_text) if p]
    return " – ".join(parts) if parts else None


def _ref(d: DutyFact, job_index: int | None = None, job: JobFact | None = None,
         tenure: Tenure | None = None) -> EvidenceRef:
    return EvidenceRef(
        excerpt=d.excerpt,
        section=d.section,
        page=d.page,
        job_index=job_index,
        employer=job.employer if job else None,
        title=job.title if job else None,
        dates_as_written=_dates_as_written(job) if job else None,
        calculated_tenure=tenure.display() if tenure else None,
    )


def _job_label(ref: EvidenceRef) -> str:
    who = " at ".join(p for p in (ref.title, ref.employer) if p) or "a job entry"
    when = "; ".join(p for p in (ref.dates_as_written, ref.calculated_tenure) if p)
    where = f", {ref.section}" if ref.section else ""
    return f"{who}{f' ({when})' if when else ''}{where}"


def score_criterion(criterion: str, facts: CandidateFacts, tenures: list[Tenure]) -> CriterionResult:
    rate = RATERS[criterion]
    # (strength, tenure_min, end recency, -job index, -duty index) → highest wins.
    best: tuple[tuple[int, int, int, int, int], Rating, tuple[str, ...], EvidenceRef] | None = None
    considered: list[Considered] = []

    for j_idx, (job, tenure) in enumerate(zip(facts.jobs, tenures)):
        for d_idx, duty in enumerate(job.duties):
            result = rate(duty)
            if result is None:
                continue
            rating, missing, note = result
            ref = _ref(duty, j_idx, job, tenure)

            if duty.source_section_type != "job_duty":
                if rating != "No":
                    considered.append(Considered("not_tied_to_job", rating,
                                                 "not described as a duty of this job", ref))
                continue
            if tenure.status == "excluded_by_tenure":
                if rating != "No":
                    considered.append(Considered("excluded_by_tenure", rating,
                                                 "excluded by tenure (job shorter than 12 months)", ref))
                continue
            if tenure.status in ("uncertain", "unknown"):
                if rating != "No":
                    considered.append(Considered("tenure_uncertain", rating,
                                                 "tenure uncertain – human review (12 months not documented)", ref))
                continue

            # Qualifying job.
            if rating == "No":
                considered.append(Considered("does_not_qualify", "No", note or "does not qualify", ref))
                continue
            end_recency = tenure.end.latest if tenure.end else 0
            key = (rules.RATING_STRENGTH[rating], tenure.months_min, end_recency, -j_idx, -d_idx)
            if best is None or key > best[0]:
                best = (key, rating, missing, ref)

    for duty in facts.unattached_duties:
        result = rate(duty)
        if result is not None and result[0] != "No":
            considered.append(Considered("not_tied_to_job", result[0],
                                         "not tied to a qualifying job", _ref(duty)))

    label = rules.CRITERION_LABELS[criterion]
    if best is None:
        rating: Rating = "No"
        missing: tuple[str, ...] = ()
        support = None
        explanation = f"{label}: No – no qualifying evidence in any single job of at least 12 months."
        if any(c.status == "excluded_by_tenure" for c in considered):
            explanation += " Evidence in a job shorter than 12 months was excluded by tenure."
        if any(c.status == "tenure_uncertain" for c in considered):
            explanation += " Evidence in a job with uncertain tenure needs human review."
        if any(c.status == "not_tied_to_job" for c in considered):
            explanation += " Mentions outside a job entry are not tied to a qualifying job."
        notes = sorted({c.reason for c in considered if c.status == "does_not_qualify"})
        if notes:
            explanation += " Considered but not qualifying: " + "; ".join(notes) + "."
    else:
        _, rating, missing, support = best
        explanation = f"{label}: {rating} – {_job_label(support)}."
        if missing:
            explanation += " Missing: " + "; ".join(missing) + "."

    return CriterionResult(
        criterion=criterion,
        rating=rating,
        points=rules.POINTS[criterion][rating],
        missing_facts=missing,
        support=support,
        considered=tuple(considered),
        explanation=explanation,
    )


# =============================================================================================
# Gates (§7)
# =============================================================================================

_ACCOUNTING_RE = re.compile(r"\baccount(?:ing|ancy)\b|\b(?:macc|bacc|mpacc|macy|bacy)\b", re.IGNORECASE)
_MINOR_RE = re.compile(r"(?:with\s+an?\s+)?\bminors?\b\s*(?:in|:)?\s*[^,;|]*", re.IGNORECASE)
_GENERIC_DEGREE_WORDS = frozenset(
    """
    bachelor bachelors master masters associate associates doctor doctorate diploma degree
    of in the and with science sciences art arts applied general honors honours cum laude magna
    summa major concentration b a s m d sc bs ba ms ma aa as aas bsc msc phd ph
    university college institute school academy community state polytechnic
    """.split()
)


def _degree_status(e: EducationFact) -> DegreeStatus:
    """Expected only if stated, or the date is ongoing / after December 2026 (G1, D7)."""
    if e.status == "expected" or education_in_progress(e.date_text):
        return "expected"
    return "completed"


def _graduates_in_evaluation_month(e: EducationFact) -> bool:
    """Completion dated December 2026 (the evaluation month): counted as completed (PRD §6), but
    whether it happened by December 16 is not documented, so a human should check."""
    found = find_dates(e.date_text)
    return bool(found) and found[-1].precision != "ongoing" and found[-1].latest == rules.EVALUATION_MONTH \
        and _degree_status(e) == "completed"


def _unspace(text: str) -> str:
    """Join letter-spaced runs of 3+ one-character tokens: "B . S : A C C O U N T I N G" → "B.S:ACCOUNTING"."""
    out: list[str] = []
    run: list[str] = []

    def flush() -> None:
        out.extend(["".join(run)] if len(run) >= 3 else run)
        run.clear()

    for token in text.split():
        if len(token) == 1:
            run.append(token)
        else:
            flush()
            out.append(token)
    flush()
    return " ".join(out)


def _field_text(e: EducationFact) -> str | None:
    """The degree's field: major/concentration, else the degree name minus minors (G4b)."""
    stated = [_unspace(t) for t in (e.major_text, e.concentration_text) if t and t.strip()]
    if stated:
        return " / ".join(stated)
    # Field from the degree name: only the part before the first comma (school and date follow it).
    name = _MINOR_RE.sub(" ", _unspace(e.degree_text or "")).split(",")[0]
    tokens = re.sub(r"[^\w\s]", " ", name.replace("'", "").replace("’", "")).lower().split()
    remaining = [t for t in tokens if t not in _GENERIC_DEGREE_WORDS and not t.isdigit()]
    return name.strip() if remaining else None


# A major or concentration written inside the degree name: "…, Concentration in Accounting".
_FIELD_MARKER_RE = re.compile(
    r"\b(?:concentrat\w*|major(?:ing|ed)?|emphasis|speciali[sz]\w*|option|track)\b\s*(?:in|on|:|-|–)?\s*([^,;|()]*)",
    re.IGNORECASE)
# "Bachelor of Science, Accounting": the field alone after the degree name, not "Accounting Club".
_FIELD_AFTER_COMMA_RE = re.compile(
    r"\s*(?:in\s+)?account(?:ing|ancy)\s*(?:(?:and|&|/)\s*[\w ]{1,30})?\s*(?:\(.*\))?\s*$", re.IGNORECASE)


def _is_accounting(e: EducationFact) -> bool:
    """An explicit Accounting major or concentration (§7). A minor never counts (G3)."""
    stated = [_MINOR_RE.sub(" ", _unspace(t)) for t in (e.major_text, e.concentration_text) if t and t.strip()]
    if any(_ACCOUNTING_RE.search(t) for t in stated):
        return True
    name = _MINOR_RE.sub(" ", _unspace(e.degree_text or ""))
    if any(_ACCOUNTING_RE.search(m.group(1)) for m in _FIELD_MARKER_RE.finditer(name)):
        return True  # the Rules' own example: "B.A. in Business Administration, Concentration in Accounting"
    if stated:
        return False
    first, *rest = name.split(",")
    if _field_text(e) and _ACCOUNTING_RE.search(first):
        return True
    return any(_FIELD_AFTER_COMMA_RE.match(part) for part in rest)


def _edu_ref(e: EducationFact) -> EvidenceRef:
    return EvidenceRef(excerpt=e.excerpt or e.degree_text, section=e.section, page=e.page,
                       dates_as_written=e.date_text)


def degree_gate(education: tuple[EducationFact, ...]) -> GateResult:
    gate = "Accounting degree"
    met = [e for e in education
           if e.level == "bachelor" and _degree_status(e) == "completed" and _is_accounting(e)]
    if met:
        return GateResult(gate, "Met", f"Bachelor's degree with an Accounting major or "
                          f"concentration: {met[0].degree_text}", (_edu_ref(met[0]),))

    # Accounting studied, but not as a completed bachelor's → Unverified (G4a).
    accounting = [e for e in education if e.level != "certificate" and _is_accounting(e)]
    if accounting:
        flags: list[str] = []
        other_bachelor = any(
            e.level == "bachelor" and _degree_status(e) == "completed" and not _is_accounting(e)
            and _field_text(e) for e in education
        )
        if other_bachelor and any(e.level in ("master", "doctorate") for e in accounting):
            flags.append(rules.FLAG_ACCOUNTING_MASTERS)
        listed = "; ".join(e.degree_text for e in accounting)
        return GateResult(gate, "Unverified", "Accounting degree documented, but not a completed "
                          f"bachelor's: {listed}", tuple(_edu_ref(e) for e in accounting), tuple(flags))

    # Any completed degree documented in another field → mismatch (G4, Rules literal).
    other = [e for e in education if e.level in rules.DEGREE_LEVELS
             and _degree_status(e) == "completed" and _field_text(e)]
    if other:
        return GateResult(gate, "Documented mismatch", "Completed degree in another field with no "
                          f"Accounting major or concentration: {other[0].degree_text}",
                          tuple(_edu_ref(e) for e in other))

    if not education:
        return GateResult(gate, "Unverified", "No degree information in the resume")
    return GateResult(gate, "Unverified", "Degree field unclear or degree not completed",
                      tuple(_edu_ref(e) for e in education))


_TECHNIQUE_LABELS = {
    "pivot_tables": "PivotTables", "vlookup": "VLOOKUP", "xlookup": "XLOOKUP",
    "index_match": "INDEX-MATCH", "power_query": "Power Query", "power_pivot": "Power Pivot",
    "vba_macros": "VBA/macros", "substantiated_workflow": "substantiated Excel workflow",
    "generic_mention": "generic Excel mention", "states_no_excel": "states no Excel use",
}


def excel_gate(evidence: tuple[ExcelFact, ...]) -> GateResult:
    gate = "Advanced Excel"
    found = {e.technique for e in evidence}
    pivot_lookup = "pivot_tables" in found and bool(found & rules.LOOKUP_TECHNIQUES)
    standalone = found & rules.STANDALONE_EXCEL_TECHNIQUES
    concrete = pivot_lookup or bool(standalone)
    names = ", ".join(_TECHNIQUE_LABELS[t] for t in sorted(found))

    if concrete and "states_no_excel" in found:
        return GateResult(gate, "Unverified", f"Concrete Excel evidence and a statement of no Excel "
                          f"use: {names}", tuple(_x_ref(e) for e in evidence),
                          (rules.FLAG_EXCEL_CONTRADICTION,))
    if concrete:
        supporting = tuple(_x_ref(e) for e in evidence
                           if e.technique not in ("generic_mention", "states_no_excel"))
        only_g5 = not pivot_lookup and standalone <= rules.ASSUMPTION_G5_TECHNIQUES
        # A described build with no named technique is the softest way to meet the gate (G8).
        workflow_only = not pivot_lookup and standalone == {"substantiated_workflow"}
        return GateResult(gate, "Met", f"Concrete Excel techniques: {names}", supporting,
                          (rules.FLAG_EXCEL_WORKFLOW_ONLY,) if workflow_only else (),
                          met_only_by_assumption_g5=only_g5)
    if "states_no_excel" in found:
        return GateResult(gate, "Documented mismatch", "The resume states the candidate does not use "
                          "Excel", tuple(_x_ref(e) for e in evidence if e.technique == "states_no_excel"))
    if not found:
        return GateResult(gate, "Unverified", "No Excel mention")
    specific = found - {"generic_mention"}
    if specific:
        return GateResult(gate, "Unverified", f"Single technique without a matching lookup: {names}",
                          tuple(_x_ref(e) for e in evidence))
    return GateResult(gate, "Unverified", "Generic Excel mention only",
                      tuple(_x_ref(e) for e in evidence))


def _x_ref(e: ExcelFact) -> EvidenceRef:
    return EvidenceRef(excerpt=e.excerpt, section=e.section, page=e.page)


# =============================================================================================
# Candidate total (§6)
# =============================================================================================


def score_candidate(facts: CandidateFacts) -> CandidateScore:
    tenures = [tenure_from_texts(j.start_text, j.end_text, j.date_excerpt) for j in facts.jobs]
    results = {c: score_criterion(c, facts, tenures) for c in RATERS}

    ar_score = results["materials_invoicing"].points + results["ar_follow_through"].points
    total = ar_score + results["payroll"].points  # vendor AP is never added (§2)

    deg, xl = degree_gate(facts.education), excel_gate(facts.excel)

    review: list[str] = []
    if any(e.level == "bachelor" and _graduates_in_evaluation_month(e) for e in facts.education):
        review.append(rules.FLAG_GRADUATION_EVALUATION_MONTH)
    for g in (deg, xl):
        if g.status == "Unverified":
            review.append(f"{g.gate} gate unverified – human review")
        review.extend(g.flags)
    for c in results.values():
        if any(x.status == "tenure_uncertain" for x in c.considered):
            review.append(f"{rules.CRITERION_LABELS[c.criterion]}: evidence in a job with uncertain tenure")

    jobs = tuple(
        JobTenure(i, j.employer, j.title, _dates_as_written(j), t)
        for i, (j, t) in enumerate(zip(facts.jobs, tenures))
    )
    return CandidateScore(
        materials_invoicing=results["materials_invoicing"],
        ar_follow_through=results["ar_follow_through"],
        payroll=results["payroll"],
        vendor_ap=results["vendor_ap"],
        ar_score=ar_score,
        total=total,
        degree_gate=deg,
        excel_gate=xl,
        jobs=jobs,
        review_reasons=tuple(dict.fromkeys(review)),
    )
