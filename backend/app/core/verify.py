"""Verification of every AI output against the resume text (PRD §8), then conversion to the plain
facts that `scoring.py` consumes.

- Every excerpt must be found in the evidence text: exact after normalisation, else a RapidFuzz
  partial match ≥ 95 with similar length (`verified_fuzzy`). Not found → dropped and logged.
- Literal fields (name, employer, title, dates, degree, major…) must also appear in the text.
- Code, not the AI, assigns each excerpt's section and page from its position, and shows the
  ORIGINAL text span (not the normalised one).
- A duty tagged as a job duty is downgraded if its excerpt sits in a section that holds no job
  header (e.g. a Skills list) — never upgraded (assumption E5).
- Light keyword guards reject tags whose excerpt does not mention the tagged subject (V3, V4).

No scoring happens here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import PurePath

from rapidfuzz import fuzz

from app.core.ingest import IngestResult
from app.core.names import family_name as derive_family
from app.core.normalize import normalize, normalize_with_map
from app.core.schemas import DutyOut, ResumeExtraction
from app.core.scoring import CandidateFacts, DutyFact, EducationFact, ExcelFact, JobFact
from app.core.sections import Section, section_at

FUZZY_MIN_SCORE = 95.0
FUZZY_MIN_LENGTH = 20  # shorter strings must match exactly (after normalisation)
FUZZY_LENGTH_TOLERANCE = 0.15
NEAR_DEGREE_WINDOW = 300  # a major/concentration/minor must sit this close to its degree (V5)
_UNDECODABLE_RE = re.compile(r"\b([A-Za-z])\1{3,}\b")

# Sections that may hold job duties only if a job header sits inside them.
_SOURCE_FOR_KIND = {"skills": "skills_list", "summary": "summary", "projects": "project"}

# V3: a duty's excerpt must mention its subject. Lenient synonym lists; rejects mislabelled tags.
_DUTY_GUARDS: dict[str, re.Pattern[str]] = {
    "customer_invoicing": re.compile(r"invoic|bill", re.I),
    "customer_account_reconciliation": re.compile(r"reconcil", re.I),
    "cash_application": re.compile(r"cash|payment|remittance|receipt|deposit|lockbox|appl(y|ied|ication)|post", re.I),
    "collections": re.compile(r"collect|past[- ]?due|delinquen|overdue|outstanding|dunning|aging|follow(ed|ing)?[- ]?up|unpaid"
                              r"|late pay|non-?payment|delayed payment|reminder|not (come|been) (in|received)|recover|recoup"
                              r"|recuperat|credit limit|receivable", re.I),
    "gl_or_bank_reconciliation": re.compile(r"reconcil", re.I),
    "payroll_processing": re.compile(r"payroll|pay ?roll|wage|timesheet|time ?sheet|time ?card|paycheck|direct deposit|adp|paychex"
                                     r"|gusto|overtime|deduction|\bpay\b|final (pay|check)|timekeep|time entry|employee time"
                                     r"|hours|garnish|commission|exempt|bi-?weekly|semi-?monthly|401 ?k|child support|per diem"
                                     r"|labor|salar", re.I),
    "payroll_adjacent": re.compile(r"payroll|pay ?roll|wage|941|940|w-?2|w-?4|1099|tax|paycheck|adp|paychex", re.I),
    "vendor_ap": re.compile(r"vendor|supplier|payable|\bap\b|a/p|invoice|purchase order|\bpo\b|\bpos\b|3-?way|three-?way|disburse", re.I),
}

# V4: an Excel tag's excerpt must contain the technique.
_EXCEL_GUARDS: dict[str, re.Pattern[str]] = {
    "pivot_tables": re.compile(r"(?<!power )(?<!power-)pivot", re.I),
    "vlookup": re.compile(r"v[\s-]?look[\s-]?ups?", re.I),  # VLOOKUP, V-lookup, "v-look ups"
    "xlookup": re.compile(r"x[\s-]?look[\s-]?ups?", re.I),
    "index_match": re.compile(r"index", re.I),
    "power_query": re.compile(r"power[ -]?query", re.I),
    "power_pivot": re.compile(r"power[ -]?pivot", re.I),
    "vba_macros": re.compile(r"\bvba\b|macro", re.I),
    "substantiated_workflow": re.compile(r"excel|spreadsheet|workbook", re.I),
    "generic_mention": re.compile(r"excel|spreadsheet", re.I),
    "states_no_excel": re.compile(r"excel", re.I),
}


@dataclass(frozen=True)
class Located:
    start: int  # original text offsets
    end: int
    method: str  # "exact" | "fuzzy"


@dataclass
class VerifiedResume:
    candidate_name: str  # exactly as written in the resume (or the file name if not verified)
    name_verified: bool
    family_name: str
    facts: CandidateFacts
    embedded_instructions: list[dict] = field(default_factory=list)  # {excerpt, section, page}
    dropped: list[dict] = field(default_factory=list)  # {field, value, reason}
    adjustments: list[dict] = field(default_factory=list)  # {field, value, change}
    verified_exact: int = 0
    verified_fuzzy: int = 0


class _Text:
    """The evidence text with a normalised copy for matching."""

    def __init__(self, ingest: IngestResult):
        self.ingest = ingest
        self.raw = ingest.text
        self.norm, self.index_map = normalize_with_map(ingest.text)

    def locate(self, value: str | None) -> Located | None:
        if not value:
            return None
        needle = normalize(value)
        if not needle:
            return None
        pos = self.norm.find(needle)
        if pos >= 0:
            return Located(self.index_map[pos], self.index_map[pos + len(needle) - 1] + 1, "exact")
        if len(needle) < FUZZY_MIN_LENGTH:
            return None
        alignment = fuzz.partial_ratio_alignment(needle, self.norm, score_cutoff=FUZZY_MIN_SCORE)
        if alignment is None:
            return None
        span = alignment.dest_end - alignment.dest_start
        if abs(span - len(needle)) > FUZZY_LENGTH_TOLERANCE * len(needle) or span <= 0:
            return None
        return Located(self.index_map[alignment.dest_start],
                       self.index_map[alignment.dest_end - 1] + 1, "fuzzy")

    def locate_near(self, value: str | None, anchor: Located, window: int) -> Located | None:
        """Exact (normalised) match whose position is within `window` chars of `anchor`."""
        needle = normalize(value) if value else ""
        if not needle:
            return None
        pos = self.norm.find(needle)
        while pos >= 0:
            start = self.index_map[pos]
            end = self.index_map[pos + len(needle) - 1] + 1
            if anchor.start - window <= start <= anchor.end + window:
                return Located(start, end, "exact")
            pos = self.norm.find(needle, pos + 1)
        return None

    def original(self, loc: Located) -> str:
        return self.raw[loc.start:loc.end]

    def display(self, loc: Located) -> str:
        """Original text with line breaks collapsed, for names, titles and other literals."""
        return " ".join(self.raw[loc.start:loc.end].split())

    def section(self, loc: Located) -> Section | None:
        return section_at(self.ingest.sections, loc.start) if self.ingest.sections else None

    def page(self, loc: Located) -> int | None:
        return self.ingest.page_at(loc.start)


_EXPECTED_RE = re.compile(r"\b(expected|expecting|anticipated|in progress|in-progress|candidate|pursuing|"
                          r"currently|current|present|ongoing|projected|graduating|will graduate|enrolled|to be|"
                          r"not completed|incomplete|did not complete|not finished|unfinished|withdrew)\b", re.I)


def _says_expected(text: _Text, degree: Located, date_text: str | None) -> bool:
    """Is a not-yet-completed degree stated near the degree (its line and the next two), in an
    Education section (two-column layouts separate dates from degrees), or in its date? Only used to
    keep the AI's "expected", so a wider search errs towards Unverified."""
    raw = text.raw
    start = raw.rfind("\n", 0, degree.start) + 1
    end = degree.end
    for _ in range(3):
        nxt = raw.find("\n", end + 1)
        end = len(raw) if nxt < 0 else nxt
    windows = [raw[start:end], date_text or ""]
    windows += [raw[sec.start:sec.end] for sec in text.ingest.sections if sec.kind == "education"]
    return any(_EXPECTED_RE.search(w) for w in windows)


EvidenceText = _Text  # public name, reused by Q&A to verify quotes the same way


def _fallback_name(file_name: str) -> str:
    return PurePath(file_name).stem


def verify_extraction(ingest: IngestResult, extraction: ResumeExtraction) -> VerifiedResume:
    text = _Text(ingest)
    dropped: list[dict] = []
    adjustments: list[dict] = []
    counts = {"exact": 0, "fuzzy": 0}

    def check(field_name: str, value: str | None) -> Located | None:
        """Locate a value; log and return None if it is not in the resume."""
        if value is None or not str(value).strip():
            return None
        loc = text.locate(value)
        if loc is None:
            dropped.append({"field": field_name, "value": value, "reason": "not found in the resume text"})
        else:
            counts[loc.method] += 1
        return loc

    def literal(field_name: str, value: str | None) -> str | None:
        """A literal field is kept exactly as written in the resume (line breaks collapsed), or dropped."""
        loc = check(field_name, value)
        return text.display(loc) if loc else None

    def literal_near(field_name: str, value: str | None, anchor: Located) -> str | None:
        """A literal that must sit next to its anchor (e.g. a major next to its degree)."""
        if value is None or not str(value).strip():
            return None
        loc = text.locate_near(value, anchor, NEAR_DEGREE_WINDOW)
        if loc is None:
            dropped.append({"field": field_name, "value": value,
                            "reason": "not found next to the degree it belongs to"})
            return None
        counts["exact"] += 1
        return text.display(loc)

    # --- candidate name ------------------------------------------------------------------------
    name_loc = check("candidate_name", extraction.candidate_name)
    if name_loc:
        name, name_ok = _readable_name(text.display(name_loc), extraction.family_name), True
    else:
        name, name_ok = _fallback_name(ingest.file_name), False
    fam = derive_family(name, extraction.family_name if name_ok else None)

    # --- jobs ------------------------------------------------------------------------------------
    job_anchor_sections: set[int] = set()
    sections = ingest.sections

    def section_index(loc: Located) -> int | None:
        for i, s in enumerate(sections):
            if s.start <= loc.start < s.end:
                return i
        return None

    verified_jobs: list[tuple[JobFact, list[tuple[DutyOut, Located]]]] = []
    for j_idx, job in enumerate(extraction.jobs):
        prefix = f"jobs[{j_idx}]"
        employer = literal(f"{prefix}.employer", job.employer)
        title = literal(f"{prefix}.title", job.title)
        start_text = literal(f"{prefix}.start_text", job.start_text)
        end_text = literal(f"{prefix}.end_text", job.end_text)
        date_loc = check(f"{prefix}.date_excerpt", job.date_excerpt)
        date_excerpt = text.display(date_loc) if date_loc else None

        anchors = [loc for loc in (text.locate(job.title) if title else None,
                                   text.locate(job.employer) if employer else None, date_loc) if loc]
        for loc in anchors:
            idx = section_index(loc)
            if idx is not None:
                job_anchor_sections.add(idx)
        head = anchors[0] if anchors else None

        duties: list[tuple[DutyOut, Located]] = []
        for d_idx, duty in enumerate(job.duties):
            loc = _check_duty(f"{prefix}.duties[{d_idx}]", duty, check, dropped)
            if loc:
                duties.append((duty, loc))
        verified_jobs.append((
            JobFact(employer=employer, title=title, start_text=start_text, end_text=end_text,
                    date_excerpt=date_excerpt, duties=(),
                    section=text.section(head).name if head and text.section(head) else None,
                    page=text.page(head) if head else None),
            duties,
        ))

    def to_duty_fact(field_name: str, duty: DutyOut, loc: Located) -> DutyFact:
        source = duty.source_section_type
        sec = text.section(loc)
        idx = section_index(loc)
        if source == "job_duty" and idx is not None and idx not in job_anchor_sections:
            new_source = _SOURCE_FOR_KIND.get(sec.kind if sec else "", "other")
            adjustments.append({"field": field_name, "value": duty.excerpt,
                                "change": f"source job_duty → {new_source}: excerpt is in "
                                          f"'{sec.name if sec else '?'}', which holds no job header"})
            source = new_source
        subject, involvement, notes = downgrade_claims(duty)
        adjustments.extend({"field": field_name, "value": duty.excerpt, "change": n} for n in notes)
        return DutyFact(
            category=duty.category,
            involvement=involvement,
            source_section_type=source,
            excerpt=text.original(loc),
            invoice_subject=subject if duty.category == "customer_invoicing" else None,
            account_side=duty.account_side if duty.category == "customer_account_reconciliation" else None,
            section=sec.name if sec else None,
            page=text.page(loc),
        )

    jobs: list[JobFact] = []
    for j_idx, (job, duties) in enumerate(verified_jobs):
        facts = tuple(to_duty_fact(f"jobs[{j_idx}].duties[{k}]", d, loc) for k, (d, loc) in enumerate(duties))
        jobs.append(JobFact(job.employer, job.title, job.start_text, job.end_text, job.date_excerpt,
                            facts, job.section, job.page))

    unattached: list[DutyFact] = []
    for d_idx, duty in enumerate(extraction.other_duties):
        loc = _check_duty(f"other_duties[{d_idx}]", duty, check, dropped)
        if loc:
            fact = to_duty_fact(f"other_duties[{d_idx}]", duty, loc)
            if fact.source_section_type == "job_duty":  # outside any job entry: never a job duty
                sec = text.section(loc)
                fact = DutyFact(**{**fact.__dict__, "source_section_type":
                                   _SOURCE_FOR_KIND.get(sec.kind if sec else "", "other")})
            unattached.append(fact)

    # --- education -------------------------------------------------------------------------------
    education: list[EducationFact] = []
    for e_idx, edu in enumerate(extraction.education):
        prefix = f"education[{e_idx}]"
        degree_loc = check(f"{prefix}.degree_text", edu.degree_text)
        if degree_loc is None:
            continue  # a degree that is not in the text never reaches the gate
        excerpt_loc = check(f"{prefix}.excerpt", edu.excerpt) or degree_loc
        status = edu.status
        if status == "expected" and not _says_expected(text, degree_loc, edu.date_text):
            status = "unknown"  # gate then decides from the dates (in progress only if they run past Dec 2026)
            adjustments.append({"field": f"{prefix}.status", "value": edu.degree_text,
                                "change": "status expected → unknown: no 'expected/in progress' wording near the degree"})
        education.append(EducationFact(
            degree_text=text.display(degree_loc),
            level=edu.level,
            major_text=literal_near(f"{prefix}.major_text", edu.major_text, degree_loc),
            concentration_text=literal_near(f"{prefix}.concentration_text", edu.concentration_text, degree_loc),
            minor_text=literal_near(f"{prefix}.minor_text", edu.minor_text, degree_loc),
            status=status,
            date_text=literal(f"{prefix}.date_text", edu.date_text),
            excerpt=text.original(excerpt_loc),
            section=sec.name if (sec := text.section(excerpt_loc)) else None,
            page=text.page(excerpt_loc),
        ))

    # --- Excel evidence ---------------------------------------------------------------------------
    excel: list[ExcelFact] = []
    for x_idx, ev in enumerate(extraction.excel_evidence):
        field_name = f"excel_evidence[{x_idx}]"
        loc = check(field_name, ev.excerpt)
        if loc is None:
            continue
        original = text.original(loc)
        if not _EXCEL_GUARDS[ev.technique].search(original):
            dropped.append({"field": field_name, "value": ev.excerpt,
                            "reason": f"excerpt does not mention {ev.technique}"})
            continue
        excel.append(ExcelFact(ev.technique, original,
                               sec.name if (sec := text.section(loc)) else None, text.page(loc)))

    # --- embedded instructions (report only, never used by scoring) --------------------------------
    embedded: list[dict] = []
    for i, item in enumerate(extraction.embedded_instructions):
        loc = check(f"embedded_instructions[{i}]", item.excerpt)
        if loc and _mostly_undecodable(text.original(loc)):
            dropped.append({"field": f"embedded_instructions[{i}]", "value": item.excerpt,
                            "reason": "undecodable characters, not an instruction"})
            continue
        if loc:
            embedded.append({"excerpt": text.original(loc),
                             "section": sec.name if (sec := text.section(loc)) else None,
                             "page": text.page(loc)})

    return VerifiedResume(
        candidate_name=name,
        name_verified=name_ok,
        family_name=fam,
        facts=CandidateFacts(jobs=tuple(jobs), education=tuple(education), excel=tuple(excel),
                             unattached_duties=tuple(unattached)),
        embedded_instructions=embedded,
        dropped=dropped,
        adjustments=adjustments,
        verified_exact=counts["exact"],
        verified_fuzzy=counts["fuzzy"],
    )


def _readable_name(name: str, family: str | None) -> str:
    """A letter-spaced name ("K A S ON DR A B R A XTON") joined into words, keeping its letters (V2a).

    The letters are exactly as written; only the spacing is restored, splitting at the verified
    family name when it ends the name ("KASONDRA BRAXTON")."""
    tokens = name.split()
    if len(tokens) < 4 or sum(len(t) <= 2 for t in tokens) < 0.6 * len(tokens):
        return name
    squashed = "".join(tokens)
    fam = "".join((family or "").split())
    if fam and len(fam) < len(squashed) and squashed.casefold().endswith(fam.casefold()):
        return f"{squashed[:-len(fam)]} {squashed[-len(fam):]}"
    return squashed


def _mostly_undecodable(value: str) -> bool:
    letters = sum(c.isalpha() for c in value)
    garbled = sum(len(m.group(0)) for m in _UNDECODABLE_RE.finditer(value))
    return bool(letters) and garbled / letters >= 0.3


# Scoring Rules §1: "The resume must describe invoicing for physical products or materials" and
# "a mixed invoice qualifies if it explicitly includes materials". A materials tag whose own excerpt
# names no physical product is downgraded to "unclear" (→ Maybe with the missing fact), never dropped.
# "Shipment", "shipped" and "shipping" are not in the list: they say that something was moved, not
# what was invoiced, and a carrier bills for the shipping itself (docs/ASSUMPTIONS.md V7b).
_PHYSICAL_RE = re.compile(
    r"\b((?<!billing )(?<!marketing )(?<!training )(?<!reference )(?<!promotional )(?<!presentation )"
    r"(?<!support )(?<!audit )(?<!meeting )materials?|products?|goods|equipment|parts|spare part|inventor(?:y|ies)|merchandise|supplies|"
    r"freights?|bills? of lading|hardware|machinery|machines?|components?|steel|metals?|alumin(?:um|ium)|"
    r"copper|brass|pipes?|tubing|lumber|timber|coils?|wire|cables?|concrete|cement|chemicals?|fuel|lubricants?|"
    r"vehicles?|devices?|tools?|fixtures?|panels?|modules|furniture|apparel|commodit(?:y|ies)|sku|"
    r"bill of materials|raw materials?|crude|oil|petroleum|condensate|ngl'?s?|natural gas|gas|propane|diesel|"
    r"gasoline|food|beverages?|pastr(?:y|ies)|(?<!line )items?|scrap|aggregates?|grain|lumber)\b", re.I)
# Oversight wording with no hands-on verb: the AI's "personal" is downgraded to "unclear" (→ Maybe).
_OVERSIGHT_RE = re.compile(
    r"\b(overs(?:ee|ees|eeing|aw|een|ight)|supervis\w*|led (?:a |the )?team|managed (?:a |the )?team|"
    r"team of|direct(?:ed|ing|s)? (?:a |the )?(?:team|staff)|coordinat\w*)\b", re.I)
_HANDS_ON_RE = re.compile(
    r"\b(prepar\w*|process\w*|issu\w*|creat\w*|generat\w*|enter\w*|input\w*|post(?:ed|ing|s)?|calculat\w*|"
    r"comput\w*|ran|run|running|key(?:ed)?|produc(?:ed|ing|es)|sen[dt]\w*|invoiced|billed)\b", re.I)


# Billing inside the company is not billing a customer (Rules §1: "customer invoices").
_INTERNAL_BILLING_RE = re.compile(r"\b(inter-?company|intra-?company|internal billing|internal invoic\w*)\b", re.I)
_CUSTOMER_WORD_RE = re.compile(r"\b(customers?|clients?)\b", re.I)
# Rules §1: "rent-only billing earn[s] 0". Rental wording with no sale of goods → rent_only.
_RENTAL_RE = re.compile(r"\b(re-?rent\w*|rentals?|rented|leas(?:e|es|ed|ing))\b", re.I)
_SALE_RE = re.compile(r"\b(sales?|sold|sell\w*|purchas\w*|parts|materials?|products?|goods|supplies|merchandise)\b", re.I)


def is_internal_billing(duty: DutyOut) -> bool:
    return duty.category == "customer_invoicing" and bool(_INTERNAL_BILLING_RE.search(duty.excerpt)) \
        and not _CUSTOMER_WORD_RE.search(duty.excerpt)


def downgrade_claims(duty: DutyOut) -> tuple[str | None, str, list[str]]:
    """Invoice subject and involvement after excerpt checks, plus a note for each downgrade.

    Only ever weakens a claim (towards Maybe and human review); never strengthens one."""
    subject, involvement, notes = duty.invoice_subject, duty.involvement, []
    if duty.category == "customer_invoicing" and subject in ("materials", "mixed_with_materials", "unclear") \
            and _RENTAL_RE.search(duty.excerpt) and not _SALE_RE.search(duty.excerpt):
        notes.append(f"invoice_subject {subject} → rent_only: excerpt describes rental billing only (rent-only earns 0)")
        subject = "rent_only"
    if duty.category == "customer_invoicing" and subject in ("materials", "mixed_with_materials") \
            and not _PHYSICAL_RE.search(duty.excerpt):
        notes.append(f"invoice_subject {subject} → unclear: excerpt names no physical product or material")
        subject = "unclear"
    if duty.category in ("customer_invoicing", "payroll_processing") and involvement == "personal" \
            and _OVERSIGHT_RE.search(duty.excerpt) and not _HANDS_ON_RE.search(duty.excerpt):
        notes.append("involvement personal → unclear: excerpt describes oversight with no hands-on verb")
        involvement = "unclear"
    return subject, involvement, notes


def _check_duty(field_name: str, duty: DutyOut, check, dropped: list[dict]) -> Located | None:
    if duty.category == "other":
        return None  # irrelevant duties are not kept
    loc = check(field_name, duty.excerpt)
    if loc is None:
        return None
    if is_internal_billing(duty):
        dropped.append({"field": field_name, "value": duty.excerpt,
                        "reason": "internal/intercompany billing is not customer invoicing"})
        return None
    guard = _DUTY_GUARDS.get(duty.category)
    if guard and not guard.search(duty.excerpt):
        dropped.append({"field": field_name, "value": duty.excerpt,
                        "reason": f"excerpt does not mention {duty.category} terms"})
        return None
    return loc
