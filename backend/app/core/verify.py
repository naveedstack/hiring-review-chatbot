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
- Tags that would decide a rating or a gate on their own are checked against the words of their
  excerpt and weakened when the words do not support them (V7, V12–V16). Never strengthened.
- Where a quote sits decides what it can support, whatever the AI says (V17–V22): a duty written
  under another dated entry is not counted for the job it was attached to, dates written next to
  another job are not used, a job header is only where the job's own details sit together, and a
  major, level or completed status must be written on the degree itself. Word checks look at one
  sentence or bullet at a time, so a quote cannot be padded with a neighbouring line.

No scoring happens here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import PurePath

from rapidfuzz import fuzz

from app.core.dates import EVALUATION_MONTH, date_ranges, find_dates
from app.core.ingest import IngestResult
from app.core.names import family_name as derive_family
from app.core.normalize import normalize, normalize_with_map
from app.core.schemas import DutyOut, ResumeExtraction
from app.core.scoring import CandidateFacts, DutyFact, EducationFact, ExcelFact, JobFact, _unspace
from app.core.sections import Section, section_at

FUZZY_MIN_SCORE = 95.0
FUZZY_MIN_LENGTH = 20  # shorter strings must match exactly (after normalisation)
FUZZY_LENGTH_TOLERANCE = 0.15
NEAR_DEGREE_WINDOW = 300  # a major/concentration/minor must sit this close to its degree (V5)
HEADER_GAP = 120  # a job's title, employer and dates count as its header where they sit this close (V18)
STACK_GAP = 100   # job headers stacked this close share the duties listed below them (V17)
REVIEW_PLACEMENT = ("The AI attached evidence or dates to a different job entry than the one they are "
                    "written under – not counted, human review")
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
        self._content_lines: list[int] = []  # per line: how many lines with words come before it
        seen = 0
        for line in self.raw.split("\n"):
            self._content_lines.append(seen)
            seen += bool(re.search(r"\w", line))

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

    def locate_all(self, value: str | None) -> list[Located]:
        """Every exact (normalised) occurrence, or the single fuzzy match when there is no exact one."""
        needle = normalize(value) if value else ""
        found: list[Located] = []
        pos = self.norm.find(needle) if needle else -1
        while pos >= 0:
            found.append(Located(self.index_map[pos], self.index_map[pos + len(needle) - 1] + 1, "exact"))
            pos = self.norm.find(needle, pos + 1)
        if not found and (loc := self.locate(value)):
            found.append(loc)
        return found

    def line_of(self, offset: int) -> int:
        return self.raw.count("\n", 0, offset)

    def content_line(self, offset: int) -> int:
        """Line number counting only lines that hold words (a bullet mark on its own line is skipped)."""
        return self._content_lines[self.line_of(offset)]

    def lines(self, first: int, last: int) -> str:
        """The text of lines `first`..`last` (0-based, inclusive)."""
        return "\n".join(self.raw.split("\n")[max(first, 0):last + 1])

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


# --- where things are written (V17–V22) -----------------------------------------------------------


@dataclass
class _JobPlace:
    """Where a job's own details are written in the resume."""
    names: list[Located] = field(default_factory=list)   # every occurrence of its title and employer
    dates: list[Located] = field(default_factory=list)   # every occurrence of its dates
    header: list[Located] = field(default_factory=list)  # occurrences with another of its details close by
    name_header: list[Located] = field(default_factory=list)  # title and employer where they sit together


def _gap(a: Located, b: Located) -> int:
    return max(a.start - b.end, b.start - a.end, 0)


def _job_place(text: _Text, title: str | None, employer: str | None, dates: str | None) -> _JobPlace:
    titles, employers, when = text.locate_all(title), text.locate_all(employer), text.locate_all(dates)
    groups = [g for g in (titles, employers, when) if g]

    def beside(a: Located, b: Located) -> bool:
        """Close together, a line or two apart at most, and under the same heading: a title named
        in the Summary just above "Work Experience" is not part of the header below it."""
        sec_a, sec_b = text.section(a), text.section(b)
        return _gap(a, b) <= HEADER_GAP and abs(text.content_line(a.start) - text.content_line(b.start)) <= 2 \
            and (sec_a is None or sec_b is None or sec_a.start == sec_b.start)

    def together(occ: Located, own: list[Located], others: list[list[Located]]) -> bool:
        return any(beside(occ, o) for g in others if g is not own for o in g)

    header = [o for g in groups for o in g if together(o, g, groups)]

    def whole(occs: list[Located]) -> list[Located]:
        """Occurrences that are not the tail of a longer name ("Project Accountant" inside
        "Senior Project Accountant" is another job's title)."""
        return [o for o in occs if not re.search(r"\w ?$", text.raw[max(o.start - 2, 0):o.start])]

    name_groups = [g for g in (whole(titles), whole(employers)) if g]
    name_header = [o for g in name_groups for o in g if together(o, g, name_groups)]
    return _JobPlace(titles + employers, when, header, name_header)


_BEFORE_ENTRY_DATE_RE = re.compile(r"(^|[|,(\[•·●:;/–—-]|\s{2,}|\t)\s*$")
_AFTER_ENTRY_DATE_RE = re.compile(r"^[\s\W]*$")


def entry_date_ranges(raw: str) -> list[tuple[int, int]]:
    """Date ranges written as an entry's dates: set off at the start or end of a line, not a range
    mentioned inside a sentence ("…audits for 2015-2017. Then…")."""
    found = []
    for a, b in date_ranges(raw):
        line_start = raw.rfind("\n", 0, a) + 1
        line_end = raw.find("\n", b)
        tail = raw[b:len(raw) if line_end < 0 else line_end]
        if _BEFORE_ENTRY_DATE_RE.search(raw[line_start:a]) or _AFTER_ENTRY_DATE_RE.match(tail):
            found.append((a, b))
    return found


def _dates_written_elsewhere(text: _Text, place: _JobPlace, ranges: list[tuple[int, int]]) -> str | None:
    """The date range written next to this job's title/employer, when the AI's dates sit elsewhere (V19).

    Stops a short job from borrowing a longer job's dates. Layouts that print all dates in a column
    away from the job entries are left alone: there no other range sits next to the entry."""
    if not place.name_header or not place.dates:
        return None
    name_lines = {text.line_of(n.start) for n in place.name_header}
    own_lines = {text.line_of(d.start) for d in place.dates}
    if name_lines & own_lines:
        return None  # its dates are on the line of its title or employer
    other = [(text.line_of(a), a, b) for a, b in ranges
             if not any(a < d.end and b > d.start for d in place.dates)]
    for line, a, b in other:
        if line in name_lines:
            return " ".join(text.raw[a:b].split())  # another range is on that line instead
    if min(abs(o - n) for o in own_lines for n in name_lines) <= 3:
        return None  # dates a few lines from the entry: a layout that puts them above or below
    for line, a, b in other:
        if line - 1 in name_lines:
            return " ".join(text.raw[a:b].split())
    return None


def _written_elsewhere(text: _Text, place: _JobPlace, occ: Located, ranges: list[tuple[int, int]]) -> str | None:
    """Why a duty quote does not belong to the job it was attached to, or None if it may (V17).

    Reading back from the quote to the nearest of the job's own details, no other dated entry may
    lie in between. Headers stacked directly under one another share the duties below them."""
    own = place.names + place.dates
    if not own:
        return None  # nothing of this job was found in the text: it has no dates, so it cannot score
    before = [min(o.end, occ.start) for o in own if o.start <= occ.start]
    if not before:
        return "the excerpt is written above this job's entry"
    cursor = max(before)
    for a, b in ranges:
        if a < cursor or b > occ.start:
            continue
        if a - cursor <= STACK_GAP:
            cursor = b
            continue
        return f"the excerpt is written under another dated entry ({' '.join(text.raw[a:b].split())})"
    return None


_COURSE_LIST_RE = re.compile(r"\b(course\s?work|courses|classes|modules|electives|subjects|curriculum)\b", re.I)
_FIELD_LABEL_RE = re.compile(r"\b(major(?:ing|ed)?|concentrat\w*|emphasis|speciali[sz]\w*|focus|track|option|"
                             r"field of study|program)\b", re.I)
_FIELD_LEAD_RE = re.compile(r"^[\s\W]*(?:(?:in|of)\s+)?$", re.I)
_FIELD_TAIL_RE = re.compile(r"^\s*(?:$|[^\w\s]|\s{2,}|(?:and|&|major|concentration|degree|with|at|from)\b|\d)", re.I)


def _reads_as_field(text: _Text, occ: Located, degree: Located) -> bool:
    """Is this occurrence written as the degree's major or concentration (V20)?

    It must be in the degree's own section and outside any course list, and then either on the
    degree's line, labelled (major, concentration…), or alone at the start of a line next to it."""
    sec, degree_sec = text.section(occ), text.section(degree)
    if sec is not None and (sec.kind == "coursework" or (degree_sec is not None and sec.start != degree_sec.start)):
        return False
    line_start = text.raw.rfind("\n", 0, occ.start) + 1
    line_end = text.raw.find("\n", occ.end)
    line_end = len(text.raw) if line_end < 0 else line_end
    lead, tail = text.raw[line_start:occ.start], text.raw[occ.end:line_end]
    if _COURSE_LIST_RE.search(lead):
        return False
    previous = text.raw[:line_start].rstrip().rsplit("\n", 1)[-1]
    if _COURSE_LIST_RE.search(previous) and len(previous.strip()) <= 40:
        return False  # a "Relevant Coursework" label on the line above
    line = text.line_of(occ.start)
    if occ.start < degree.end and occ.end > degree.start:
        return True
    if text.line_of(degree.start) <= line <= text.line_of(degree.end):
        return True
    if _FIELD_LABEL_RE.search(lead) or _FIELD_LABEL_RE.match(tail.strip()) \
            or _FIELD_LABEL_RE.search(text.original(occ)):
        return True
    near = text.content_line(degree.start) - 2 <= text.content_line(occ.start) <= text.content_line(degree.end) + 2
    return near and bool(_FIELD_LEAD_RE.match(lead)) and bool(_FIELD_TAIL_RE.match(tail))


_NOT_COMPLETED_RE = re.compile(
    r"\b(expected|expecting|anticipated|in progress|in-progress|pursuing|candidate for|will graduate|"
    r"graduating|currently enrolled|enrolled|not completed|incomplete|did not complete|not finished|"
    r"unfinished|withdrew|to be (?:completed|conferred|awarded))\b", re.I)


_STATUS_LINE_RE = re.compile(
    r"^[\s\W]*(?:\d|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|spring|summer|fall|autumn|winter)[a-z]*\.?\s"
    r"|expected|expecting|anticipated|in[- ]progress|pursuing|graduat|currently|not completed|incomplete)", re.I)
_BULLETS = "•●▪■"


def _stated_not_completed(text: _Text, degree: Located) -> bool:
    """Does the degree's own entry say it is not yet completed (V22)?

    Looks only at the degree's own bullet on its line, and at the next line when that line is just
    a date or a status ("Expected December 2026"), so a different entry below is never read."""
    raw = text.raw
    line_start = raw.rfind("\n", 0, degree.start) + 1
    line_end = raw.find("\n", degree.end)
    line_end = len(raw) if line_end < 0 else line_end
    start = max([line_start] + [raw.rfind(c, line_start, degree.start) + 1 for c in _BULLETS])
    end = min([line_end] + [i for i in (raw.find(c, degree.end, line_end) for c in _BULLETS) if i >= 0])
    windows = [raw[start:end]]
    next_end = raw.find("\n", line_end + 1)
    following = raw[line_end + 1:len(raw) if next_end < 0 else next_end]
    if _STATUS_LINE_RE.match(following):
        windows.append(following)
    for window in windows:
        if _NOT_COMPLETED_RE.search(window):
            return True
        if any(p.precision != "ongoing" and p.earliest > EVALUATION_MONTH for p in find_dates(window)):
            return True
        if any(find_dates(window[a:b])[-1].precision == "ongoing" for a, b in date_ranges(window)):
            return True
    return False


def _without_course_list(text: _Text, degree: Located) -> Located:
    """The degree text cut before a course list, so a course name is never read as the field (V20)."""
    m = _COURSE_LIST_RE.search(text.raw, degree.start, degree.end)
    if m is None:
        return degree
    end = len(text.raw[degree.start:m.start()].rstrip(" \t\n:–-|,;•(")) + degree.start
    cut = text.raw.rfind("\n", degree.start, end)
    relevant = re.search(r"\b(relevant|related|selected|key|major)\s*$", text.raw[degree.start:end], re.I)
    if relevant:
        end = degree.start + relevant.start()
    end = len(text.raw[degree.start:end].rstrip(" \t\n:–-|,;•(")) + degree.start
    return Located(degree.start, end, degree.method) if end > degree.start else degree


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

    def field_near(field_name: str, value: str | None, degree: Located) -> str | None:
        """A major or concentration: next to its degree and written as its field (V5, V20)."""
        if value is None or not str(value).strip():
            return None
        near = [o for o in text.locate_all(value) if o.method == "exact"
                and degree.start - NEAR_DEGREE_WINDOW <= o.start <= degree.end + NEAR_DEGREE_WINDOW]
        if not near:
            dropped.append({"field": field_name, "value": value,
                            "reason": "not found next to the degree it belongs to"})
            return None
        as_field = [o for o in near if _reads_as_field(text, o, degree)]
        if not as_field:
            dropped.append({"field": field_name, "value": value,
                            "reason": "found near the degree only in a course list or another line, "
                                      "not written as its major or concentration"})
            return None
        counts["exact"] += 1
        return text.display(as_field[0])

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

    ranges = entry_date_ranges(text.raw)  # where dated entries sit, found by code
    places: list[_JobPlace] = []
    verified_jobs: list[tuple[JobFact, list[tuple[DutyOut, Located]]]] = []
    for j_idx, job in enumerate(extraction.jobs):
        prefix = f"jobs[{j_idx}]"
        employer = literal(f"{prefix}.employer", job.employer)
        title = literal(f"{prefix}.title", job.title)
        start_text = literal(f"{prefix}.start_text", job.start_text)
        end_text = literal(f"{prefix}.end_text", job.end_text)
        date_loc = check(f"{prefix}.date_excerpt", job.date_excerpt)
        date_excerpt = text.display(date_loc) if date_loc else None

        place = _job_place(text, job.title if title else None, job.employer if employer else None,
                           job.date_excerpt if date_loc else job.start_text if start_text else None)
        other_dates = _dates_written_elsewhere(text, place, ranges)
        if other_dates:  # V19: the dates belong to another entry, so this job's length is not documented
            dropped.append({"field": f"{prefix}.date_excerpt", "value": date_excerpt or start_text,
                            "reason": f"dates are written next to a different job entry; this entry shows {other_dates}",
                            "review": REVIEW_PLACEMENT})
            start_text = end_text = date_excerpt = date_loc = None
            place.dates = []
        places.append(place)

        # V18: a job's header is where its details sit together, not a stray mention of its title.
        first = [loc for loc in (text.locate(job.title) if title else None,
                                 text.locate(job.employer) if employer else None, date_loc) if loc]
        # Dates are kept as an anchor wherever they are: some layouts print them apart from the title.
        anchors = sorted(place.header + ([date_loc] if date_loc else []), key=lambda o: o.start) \
            if place.header else first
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

    def to_duty_fact(field_name: str, duty: DutyOut, loc: Located, place: _JobPlace | None = None) -> DutyFact:
        source = duty.source_section_type
        elsewhere = None
        if source == "job_duty" and place is not None:
            # The same line can appear under two jobs: use the occurrence that sits under this one.
            for occ in text.locate_all(duty.excerpt) or [loc]:
                elsewhere = _written_elsewhere(text, place, occ, ranges)
                if elsewhere is None:
                    loc = occ
                    break
        sec = text.section(loc)
        idx = section_index(loc)
        if source == "job_duty" and idx is not None and idx not in job_anchor_sections:
            new_source = _SOURCE_FOR_KIND.get(sec.kind if sec else "", "other")
            adjustments.append({"field": field_name, "value": duty.excerpt,
                                "change": f"source job_duty → {new_source}: excerpt is in "
                                          f"'{sec.name if sec else '?'}', which holds no job header"})
            source = new_source
        elif source == "job_duty" and elsewhere:  # V17
            adjustments.append({"field": field_name, "value": duty.excerpt,
                                "change": f"source job_duty → other: {elsewhere}, not under the job it "
                                          "was attached to", "review": REVIEW_PLACEMENT})
            source = "other"
        subject, involvement, notes = downgrade_claims(duty)
        category, account_side, side_notes = reconciliation_side(duty)
        notes = notes + side_notes
        adjustments.extend({"field": field_name, "value": duty.excerpt, "change": n} for n in notes)
        return DutyFact(
            category=category,
            involvement=involvement,
            source_section_type=source,
            excerpt=text.original(loc),
            invoice_subject=subject if duty.category == "customer_invoicing" else None,
            account_side=account_side,
            section=sec.name if sec else None,
            page=text.page(loc),
        )

    jobs: list[JobFact] = []
    for j_idx, (job, duties) in enumerate(verified_jobs):
        facts = tuple(to_duty_fact(f"jobs[{j_idx}].duties[{k}]", d, loc, places[j_idx])
                      for k, (d, loc) in enumerate(duties))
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
        # The same degree name can be written twice (two schools): use the one the excerpt is about.
        occurrences = text.locate_all(edu.degree_text)
        if len(occurrences) > 1:
            degree_loc = min(occurrences, key=lambda o: _gap(o, excerpt_loc))
        degree_loc = _without_course_list(text, degree_loc)
        if not (text.content_line(degree_loc.start) - 1 <= text.content_line(excerpt_loc.start)
                and text.content_line(excerpt_loc.end) <= text.content_line(degree_loc.end) + 1) \
                and not (excerpt_loc.start <= degree_loc.start and degree_loc.end <= excerpt_loc.end):
            # V21: a quote from elsewhere in the resume says nothing about this degree.
            adjustments.append({"field": f"{prefix}.excerpt", "value": edu.excerpt,
                                "change": "excerpt replaced by the degree as written: the AI's excerpt is "
                                          "from another part of the resume"})
            excerpt_loc = degree_loc
        status = edu.status
        if status == "expected" and not _says_expected(text, degree_loc, edu.date_text):
            status = "unknown"  # gate then decides from the dates (in progress only if they run past Dec 2026)
            adjustments.append({"field": f"{prefix}.status", "value": edu.degree_text,
                                "change": "status expected → unknown: no 'expected/in progress' wording near the degree"})
        elif status != "expected" and _stated_not_completed(text, degree_loc):  # V22
            adjustments.append({"field": f"{prefix}.status", "value": edu.degree_text,
                                "change": f"status {status} → expected: the degree's own line says it is not "
                                          "yet completed"})
            status = "expected"
        level, level_note = supported_level(edu.level, text.display(degree_loc), text.original(excerpt_loc))
        if level_note:
            adjustments.append({"field": f"{prefix}.level", "value": edu.degree_text, "change": level_note})
        education.append(EducationFact(
            degree_text=text.display(degree_loc),
            level=level,
            major_text=field_near(f"{prefix}.major_text", edu.major_text, degree_loc),
            concentration_text=field_near(f"{prefix}.concentration_text", edu.concentration_text, degree_loc),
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
        technique, excel_note = supported_excel_technique(ev.technique, original)
        if excel_note:
            adjustments.append({"field": field_name, "value": ev.excerpt, "change": excel_note})
        excel.append(ExcelFact(technique, original,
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
# The product must be what was invoiced, so it has to sit in the same clause as the invoicing word
# and close to it (V7c). Words that are usually not goods are left out or fenced: "wire transfers",
# "gas mileage", "billing tools", "open items", "training modules", "freight" (a carrier's service),
# "bills of lading" (a document), and a product word that only names a contract or a team.
_PHYSICAL_RE = re.compile(
    r"\b((?<!billing )(?<!marketing )(?<!training )(?<!reference )(?<!promotional )(?<!presentation )"
    r"(?<!support )(?<!audit )(?<!meeting )materials?|products?|goods|equipment|parts(?! of\b)|spare part|"
    r"inventor(?:y|ies)|merchandise|supplies|hardware|machinery|machines?|components?|steel|metals?|"
    r"alumin(?:um|ium)|copper|brass|pipes?|tubing|lumber|timber|coils?|"
    r"wire(?! (?:transfers?|payments?|fees?|instructions?)\b)|cables?|concrete|cement|chemicals?|fuel|"
    r"lubricants?|vehicles?|devices?|hand tools?|power tools?|tooling|fixtures?|panels?|furniture|apparel|"
    r"commodit(?:y|ies)|sku|bill of materials|raw materials?|crude|oil|petroleum|condensate|ngl['’]?s?|"
    r"gas(?! (?:mileage|cards?|stations?|expenses?|receipts?|reimbursements?)\b)|propane|diesel|gasoline|"
    r"food|beverages?|pastr(?:y|ies)|scrap|aggregates?|grain)\b"
    r"(?!(?: (?:and|&|or) services?)? (?:contracts?|agreements?|knowledge|teams?|managers?|development|marketing)\b)",
    re.I)
_INVOICE_WORD_RE = re.compile(r"invoic\w*|\bbill(?:ed|ing|ings|s)?\b", re.I)
# A clause ends at a sentence stop, a bullet, a line break before a new bullet or sentence (a wrapped
# line continues in lower case), or a comma that starts a new action ("…, managed inventory").
_SENTENCE_SPLIT = r"\.(?=\s|$)|[;•●▪■|]+|\n(?=\s*[^a-z\s])"
_CLAUSE_SPLIT_RE = re.compile(_SENTENCE_SPLIT + r"|,\s*(?:and\s+)?(?=[A-Za-z]+(?:ed|ing)\b)")


# A line that ends in a joining word or mark runs on into the next one ("…invoices for\nSteel coil").
_RUN_ON_RE = re.compile(r"(\b(?:for|of|and|or|to|with|in|on|by|the|a|an|from|including|using|via|through|as|at)"
                        r"|[,&/(–-])[ \t]*\n\s*", re.I)
# One sentence or bullet. A quote may span several; each word check looks at one at a time (V16a),
# so a tag cannot be supported by words borrowed from the line next to it.
_ITEM_SPLIT_RE = re.compile(r"\.(?=\s|$)|[•●▪■|]+|\n(?=\s*[^a-z\s])")


def _clauses(excerpt: str, splitter: re.Pattern[str]) -> list[str]:
    return [" ".join(c.split()) for c in splitter.split(_RUN_ON_RE.sub(r"\1 ", excerpt)) if c and c.strip()]


def _items(excerpt: str) -> list[str]:
    return _clauses(excerpt, _ITEM_SPLIT_RE)


def _focus(excerpt: str, subject: re.Pattern[str]) -> list[str]:
    """The sentences or bullets of a quote that mention its subject (all of them if none does)."""
    items = _items(excerpt)
    return [i for i in items if subject.search(i)] or items or [excerpt]
MATERIALS_WINDOW_AFTER = 80   # "…invoices for <product>"
MATERIALS_WINDOW_BEFORE = 40  # "<product> invoices", "<product> billing"


def names_invoiced_goods(excerpt: str) -> bool:
    """Does the excerpt name a physical product as the thing invoiced (Rules §1)?"""
    for clause in _clauses(excerpt, _CLAUSE_SPLIT_RE):
        invoice_words = list(_INVOICE_WORD_RE.finditer(clause))
        for product in _PHYSICAL_RE.finditer(clause):
            for inv in invoice_words:
                if 0 <= product.start() - inv.end() <= MATERIALS_WINDOW_AFTER \
                        or 0 <= inv.start() - product.end() <= MATERIALS_WINDOW_BEFORE:
                    return True
    return False


# Oversight wording with no hands-on verb: the AI's "personal" is downgraded to "unclear" (→ Maybe).
_OVERSIGHT_RE = re.compile(
    r"\b(overs(?:ee|ees|eeing|aw|een|ight)|supervis\w*|led (?:a |the )?team|managed (?:a |the )?team|"
    r"team of|direct(?:ed|ing|s)? (?:a |the )?(?:team|staff)|coordinat\w*)\b", re.I)
_HANDS_ON_RE = re.compile(
    r"\b(prepar\w*|process\w*|issu\w*|creat\w*|generat\w*|enter\w*|input\w*|post(?:ed|ing|s)?|calculat\w*|"
    r"comput\w*|ran|run|running|key(?:ed)?|produc(?:ed|ing|es)|sen[dt]\w*|invoiced|billed)\b", re.I)


_JOINER_RE = re.compile(r"\b(and|plus|as well as|also|while)\b|[,;&/]", re.I)


def _hands_on(item: str) -> bool:
    """A hands-on verb that is the candidate's own: not what a supervised team does
    ("Supervised the team that issued invoices" has none; "Led the team and issued invoices" has)."""
    for verb in _HANDS_ON_RE.finditer(item):
        lead = [o for o in _OVERSIGHT_RE.finditer(item) if o.end() <= verb.start()]
        if not lead or _JOINER_RE.search(item[lead[-1].end():verb.start()]):
            return True
    return False


# Billing inside the company is not billing a customer (Rules §1: "customer invoices").
_INTERNAL_BILLING_RE = re.compile(r"\b(inter-?company|intra-?company|internal billing|internal invoic\w*)\b", re.I)
_CUSTOMER_WORD_RE = re.compile(r"\b(customers?|clients?)\b", re.I)
# Rules §1: "rent-only billing earn[s] 0". Rental wording with no sale of goods → rent_only.
_RENTAL_RE = re.compile(r"\b(re-?rent\w*|rentals?|rented|leas(?:e|es|ed|ing))\b", re.I)
_SALE_RE = re.compile(r"\b(sales?|sold|sell\w*|purchas\w*|parts|materials?|products?|goods|supplies|merchandise)\b", re.I)


def is_internal_billing(duty: DutyOut) -> bool:
    if duty.category != "customer_invoicing":
        return False
    focus = " | ".join(_focus(duty.excerpt, _DUTY_GUARDS["customer_invoicing"]))
    return bool(_INTERNAL_BILLING_RE.search(focus)) and not _CUSTOMER_WORD_RE.search(focus)


def downgrade_claims(duty: DutyOut) -> tuple[str | None, str, list[str]]:
    """Invoice subject and involvement after excerpt checks, plus a note for each downgrade.

    Only ever weakens a claim (towards Maybe and human review); never strengthens one."""
    subject, involvement, notes = duty.invoice_subject, duty.involvement, []
    guard = _DUTY_GUARDS.get(duty.category)
    items = _focus(duty.excerpt, guard) if guard else [duty.excerpt]
    focus = " | ".join(items)
    if duty.category == "customer_invoicing" and subject in ("materials", "mixed_with_materials", "unclear") \
            and _RENTAL_RE.search(focus) and not _SALE_RE.search(focus):
        notes.append(f"invoice_subject {subject} → rent_only: excerpt describes rental billing only (rent-only earns 0)")
        subject = "rent_only"
    if duty.category == "customer_invoicing" and subject in ("materials", "mixed_with_materials") \
            and not names_invoiced_goods(duty.excerpt):
        notes.append(f"invoice_subject {subject} → unclear: excerpt names no physical product or "
                     "material as what was invoiced")
        subject = "unclear"
    if duty.category in ("customer_invoicing", "payroll_processing") and involvement == "personal" \
            and not any(not _OVERSIGHT_RE.search(i) or _hands_on(i) for i in items):
        notes.append("involvement personal → unclear: excerpt describes oversight with no hands-on verb")
        involvement = "unclear"
    return subject, involvement, notes


# Rules §1: materials invoicing means *customer* invoices; vendor invoice work is accounts payable.
_VENDOR_WORD_RE = re.compile(r"\b(vendors?|suppliers?|payables?|a/?p)\b", re.I)
_CUSTOMER_SIDE_RE = re.compile(r"\b(customers?|clients?|receivables?|a/?r|sales|billings?|billed)\b", re.I)


def is_vendor_invoicing(duty: DutyOut) -> bool:
    """An "invoicing" line that names only the vendor side (V13)."""
    if duty.category != "customer_invoicing":
        return False
    focus = " | ".join(_focus(duty.excerpt, _DUTY_GUARDS["customer_invoicing"]))
    return bool(_VENDOR_WORD_RE.search(focus)) and not _CUSTOMER_SIDE_RE.search(focus)


# Rules §1: "General ledger reconciliation or bank reconciliation alone does not count" and
# "Vendor invoice work (accounts payable) does not count as AR". The AI's "customer" side stands
# only if the reconciling clause, or the clause it follows on from, names the customer side (V14).
_RECON_WORD_RE = re.compile(r"reconcil", re.I)
_RECON_CUSTOMER_RE = re.compile(
    r"\b(customers?|clients?|receivables?|a/?r|guests?|patients?|tenants?|residents?|payers?|chargebacks?|"
    r"unapplied|credit (?:memos?|notes?)|short[- ]?pa(?:y|id|yments?))\b", re.I)
_RECON_BILLING_RE = re.compile(r"\b(billings?|bills?|billed|invoic\w*|revenue|sales)\b", re.I)
_RECON_LEDGER_RE = re.compile(
    r"\b(bank\w*|general ledger|g/?l|balance sheet|trial balance|credit cards?|fixed assets?|"
    r"inter-?company|inventor(?:y|ies)|payroll)\b", re.I)


def reconciliation_side(duty: DutyOut) -> tuple[str, str | None, list[str]]:
    """Category and account side of a reconciliation duty after the excerpt check, plus notes.

    Only ever weakens the AI's "customer": to vendor (No), to a ledger/bank reconciliation (not AR),
    or to unclear (Maybe with the missing fact)."""
    if duty.category != "customer_account_reconciliation":
        return duty.category, None, []
    if duty.account_side != "customer":
        return duty.category, duty.account_side, []
    # "Audited tenant ledgers…; resolved discrepancies through detailed reconciliation": within one
    # sentence or bullet, the clause before the reconciling one says what was reconciled. A later
    # clause is a separate duty, and so is the bullet above.
    parts: list[str] = []
    for item in _items(duty.excerpt):
        clauses = [c for c in item.split(";") if c.strip()]
        parts += [c for i, c in enumerate(clauses)
                  if _RECON_WORD_RE.search(c) or (i + 1 < len(clauses) and _RECON_WORD_RE.search(clauses[i + 1]))]
    scope = " ".join(parts) or duty.excerpt
    if _RECON_CUSTOMER_RE.search(scope):
        return duty.category, "customer", []
    if _VENDOR_WORD_RE.search(scope):
        return duty.category, "vendor", ["account_side customer → vendor: the reconciliation names vendors "
                                         "or payables and no customer accounts"]
    if _RECON_LEDGER_RE.search(scope) and not _RECON_BILLING_RE.search(scope):
        return "gl_or_bank_reconciliation", None, [
            "category customer_account_reconciliation → gl_or_bank_reconciliation: the reconciliation "
            "names ledger or bank accounts and no customer accounts"]
    return duty.category, "unclear", ["account_side customer → unclear: the reconciliation does not "
                                      "name customer accounts"]


# Rules §7: a bachelor's degree. The AI's level stands only if the degree as written says so (V15).
_LEVEL_WORDS: dict[str, re.Pattern[str]] = {
    "bachelor": re.compile(r"\bbach[eao]l[oe]r|\bbaccalaureate|\bundergraduate degree|\bb\.?\s?(?:sc|com|tech|eng|ed)\b"
                           r"|\bb\.\s?[sa]\b|\bb\.\s?b\.\s?a\b|\bb\.\s?e\.|\bbsc\b|\bbba\b|\bbsba\b|\bbcom\b|\bbacc\b"
                           r"|\bbacy\b", re.I),
    "master": re.compile(r"\bmasters?\b|\bmaster['’]s|\bm\.?\s?(?:sc|com|acc|tax|ed|phil)\b|\bm\.\s?[sa]\b"
                         r"|\bm\.?\s?b\.?\s?a\b|\bmsc\b|\bmacc\b|\bmpacc\b|\bmacy\b|\bmst\b|\bmcom\b", re.I),
    "associate": re.compile(r"\bassociate|\ba\.\s?a\.\s?s\b|\ba\.\s?[as]\b", re.I),
    "doctorate": re.compile(r"\bdoctor|\bph\.?\s?d\b|\bd\.?b\.?a\b|\bj\.\s?d\b|\bed\.\s?d\b", re.I),
}
# Bare abbreviations count only in capitals and only in the degree text itself, so the words "as"
# or "ma", and the state in "Boston, MA", never do.
_LEVEL_ABBREVIATIONS: dict[str, re.Pattern[str]] = {
    "bachelor": re.compile(r"\b(?:BS|BA|BSA|BSBA|BBA|BFA|BSC|AB)\b"),
    "master": re.compile(r"\b(?:MS|MA|MSA|MBA|MPA|MAC)\b"),
    "associate": re.compile(r"\b(?:AA|AS|AAS)\b"),
    "doctorate": re.compile(r"\b(?:PHD|DBA|JD)\b"),
}


_NOT_A_DEGREE_RE = re.compile(r"\bcertificat\w*", re.I)


def _levels_in(value: str, abbreviations: bool) -> set[str]:
    joined = " ".join(_unspace(value).split())
    return {lvl for lvl in _LEVEL_WORDS
            if _LEVEL_WORDS[lvl].search(joined) or (abbreviations and _LEVEL_ABBREVIATIONS[lvl].search(joined))}


def supported_level(level: str, degree_text: str, excerpt: str) -> tuple[str, str | None]:
    """The degree level the resume text supports, plus a note if it differs from the AI's.

    Only degree levels are checked (they decide the gate). An unsupported level becomes the single
    level the degree text does name, else "unknown" (→ gate Unverified, never Met)."""
    if level not in _LEVEL_WORDS:
        return level, None
    named = _levels_in(degree_text, abbreviations=True)
    if level in named or level in _levels_in(excerpt, abbreviations=False):
        return level, None
    new = next(iter(named)) if len(named) == 1 else "unknown"
    if not named and _NOT_A_DEGREE_RE.search(_unspace(degree_text)):
        new = "certificate"  # "Certificate in Accounting" is not a degree at any level
    return new, f"level {level} → {new}: the degree as written does not say {level}"


# Rules §7: "a substantiated Excel workflow" meets the gate; "a generic Excel mention remains
# unverified". A workflow tag stands only if its excerpt describes building something named (V12).
_WORKFLOW_BUILD_RE = re.compile(
    r"\b(buil[dt]|building|develop\w*|design\w*|creat\w*|implement\w*|automat\w*|construct\w*|"
    r"modell?ed|programm?ed|engineer\w*|mapped)\b", re.I)
_WORKFLOW_OUTPUT_RE = re.compile(
    r"\b(models?|modell?ing|trackers?|tracking (?:system|tool|sheet)s?|calculators?|dashboards?|templates?|"
    r"schedules?|workbooks?|workpapers?|macros?|formulas?|formulae|tools?|summar(?:y|ies)|forecasts?|"
    r"analys[ie]s|reconciliations?|databases?|budgets?|sumifs?|countifs?|what-if|goal seek|solver|"
    r"conditional formatting|data validation|pivot\w*|lookups?)\b", re.I)
_NEGATION_RE = re.compile(r"\b(no|not|never|without|unfamiliar|lack\w*)\b|n['’]t\b", re.I)
_EXCEL_WORD_RE = _EXCEL_GUARDS["substantiated_workflow"]


def supported_excel_technique(technique: str, excerpt: str) -> tuple[str, str | None]:
    """An Excel tag after the excerpt check: unsupported workflow / no-Excel tags become generic."""
    if technique == "substantiated_workflow" and not any(
            _WORKFLOW_BUILD_RE.search(i) and _WORKFLOW_OUTPUT_RE.search(i) and _EXCEL_WORD_RE.search(i)
            for i in _items(excerpt)):
        return "generic_mention", ("technique substantiated_workflow → generic_mention: the excerpt does "
                                   "not describe building a named Excel model, tool or analysis")
    if technique == "states_no_excel" and not _NEGATION_RE.search(excerpt):
        return "generic_mention", ("technique states_no_excel → generic_mention: the excerpt does not say "
                                   "the candidate does not use Excel")
    return technique, None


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
    if is_vendor_invoicing(duty):
        dropped.append({"field": field_name, "value": duty.excerpt,
                        "reason": "vendor invoice work is accounts payable, not customer invoicing"})
        return None
    guard = _DUTY_GUARDS.get(duty.category)
    if guard and not guard.search(duty.excerpt):
        dropped.append({"field": field_name, "value": duty.excerpt,
                        "reason": f"excerpt does not mention {duty.category} terms"})
        return None
    return loc
