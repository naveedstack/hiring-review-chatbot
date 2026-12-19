"""Date parsing and tenure — pure functions, no LLM imports.

Every date is modelled as an interval of possible months, `earliest`..`latest`, as month indices
(`year * 12 + month - 1`). Tenure is elapsed calendar months between the start month and the end
month (Scoring Rules §4), computed as a minimum and maximum over those intervals.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from app.core.rules import EVALUATION_MONTH, MIN_TENURE_MONTHS, month_index

Precision = Literal["day", "month", "season", "year", "ongoing"]
TenureStatus = Literal["qualifies", "excluded_by_tenure", "uncertain", "unknown"]

FLAG_MISSING_DATE = "start or end date missing or unparseable"
FLAG_END_BEFORE_START = "end date is before start date"
FLAG_START_ONGOING = "start date is written as ongoing"
FLAG_END_CAPPED = "end date after December 2026 capped at December 2026"
FLAG_NOT_STARTED = "job starts after the evaluation date (December 2026)"
FLAG_OPEN_ENDED = "open-ended date range read as ongoing (to December 2026)"


@dataclass(frozen=True)
class DatePoint:
    earliest: int
    latest: int
    precision: Precision
    text: str  # the matched text, exactly as written
    inferred: bool = False  # an "ongoing" end read from an open-ended range ("Mar 2021 –"), not a word


# --- regex -------------------------------------------------------------------------------------

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH = (
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?![a-z])"
)
_MM = r"(?:0?[1-9]|1[0-2])"
_DD = r"(?:0?[1-9]|[12]\d|3[01])"
_YYYY = r"(?:19|20)\d{2}"
_SEP = r"[/.\-]"
# Numeric dates must not start or end inside a longer run of digits and separators.
_NUM_START = r"(?<!\d)(?<!\d[/.\-])"
_NUM_END = r"(?!\d)(?![/.\-]\d)"
_RANGE_SEP = r"(?:[-–—]+|to\b|through\b|thru\b|until\b|till\b)"

# Seasons (assumption D4): Winter YYYY = Jan–Mar of YYYY.
_SEASONS = {"spring": (3, 5), "summer": (6, 8), "fall": (9, 11), "autumn": (9, 11), "winter": (1, 3)}

# Alternatives are tried in order at each position, so longer forms come first.
_TOKEN_RE = re.compile(
    "|".join(
        [
            rf"(?P<mdy_name_m>{_MONTH})\.?\s+(?P<mdy_name_d>{_DD})(?:st|nd|rd|th)?,?\s+(?P<mdy_name_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<dmy_name_d>{_DD})\s+(?P<dmy_name_m>{_MONTH})\.?,?\s+(?P<dmy_name_y>{_YYYY})(?!\d)",
            rf"(?P<my_name_m>{_MONTH})\.?,?\s*(?:of\s+)?(?P<my_name_y>{_YYYY}|['’]\d{{2}})(?!\d)",
            # "May – October 2023": a month with no year takes the year of the month it runs to (D8).
            rf"(?P<bare_m>{_MONTH})\.?(?=\s*{_RANGE_SEP}\s*(?P<bare_m2>{_MONTH})\.?,?\s*(?:of\s+)?(?P<bare_y>{_YYYY})(?!\d))",
            rf"\b(?P<season>spring|summer|fall|autumn|winter)\s*,?\s*(?P<season_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<iso_ymd_y>{_YYYY})-(?P<iso_ymd_m>{_MM})-(?P<iso_ymd_d>{_DD})(?!\d)",
            rf"(?<!\d)(?P<mdy_m>{_MM}){_SEP}(?P<mdy_d>{_DD}){_SEP}(?P<mdy_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<my_m>{_MM}){_SEP}(?P<my_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<iso_ym_y>{_YYYY})-(?P<iso_ym_m>{_MM})(?!\d)",
            # Two-digit years (D3a): "01.07.20", "05/07/23", "03/21".
            rf"{_NUM_START}(?P<n3_a>\d{{1,2}})(?P<n3_sep>{_SEP})(?P<n3_b>\d{{1,2}})(?P=n3_sep)(?P<n3_y>\d{{2}}){_NUM_END}",
            rf"{_NUM_START}(?P<n2_m>{_MM})/(?P<n2_y>\d{{2}}){_NUM_END}",
            # Quarters (D9): "Q1 2020", "1Q2020", "2020 Q1".
            rf"\bQ(?P<q_n>[1-4])\s*[,'’]?\s*(?P<q_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<q2_n>[1-4])Q\s*(?P<q2_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<q3_y>{_YYYY})\s*Q(?P<q3_n>[1-4])\b",
            r"\b(?P<ongoing>present(?:ly)?|current(?:ly)?|now|today|to\s+date|till\s+date|on-?going|continuing"
            r"|continues?|still\s+(?:employed|working|there|active)|onwards?)\b",
            rf"(?<!\d)(?P<year>{_YYYY})(?!\d)",
        ]
    ),
    re.IGNORECASE,
)


def _year(text: str) -> int:
    """A four-digit year, or a two-digit one: 00–49 → 2000s, 50–99 → 1900s (D3a)."""
    text = text.lstrip("'’")
    if len(text) != 2:
        return int(text)
    return (2000 if int(text) < 50 else 1900) + int(text)


def _month_from_name(name: str) -> int:
    return _MONTHS[name[:3].lower()]


def _point(m: re.Match[str]) -> DatePoint | None:
    g = m.groupdict()
    text = m.group(0)

    def single(year: int, month: int, precision: Precision) -> DatePoint:
        idx = month_index(year, month)
        return DatePoint(idx, idx, precision, text)

    if g["mdy_name_m"]:
        return single(int(g["mdy_name_y"]), _month_from_name(g["mdy_name_m"]), "day")
    if g["dmy_name_m"]:
        return single(int(g["dmy_name_y"]), _month_from_name(g["dmy_name_m"]), "day")
    if g["my_name_m"]:
        return single(_year(g["my_name_y"]), _month_from_name(g["my_name_m"]), "month")
    if g["season"]:
        first, last = _SEASONS[g["season"].lower()]
        y = int(g["season_y"])
        return DatePoint(month_index(y, first), month_index(y, last), "season", text)
    if g["iso_ymd_y"]:
        return single(int(g["iso_ymd_y"]), int(g["iso_ymd_m"]), "day")
    if g["mdy_m"]:
        return single(int(g["mdy_y"]), int(g["mdy_m"]), "day")  # US order (assumption D3)
    if g["my_m"]:
        return single(int(g["my_y"]), int(g["my_m"]), "month")
    if g["iso_ym_y"]:
        return single(int(g["iso_ym_y"]), int(g["iso_ym_m"]), "month")
    if g["bare_m"]:
        first, last = _month_from_name(g["bare_m"]), _month_from_name(g["bare_m2"])
        # "Nov – Feb 2024" starts in the year before.
        return single(int(g["bare_y"]) - (1 if first > last else 0), first, "month")
    if g["n3_a"]:
        # Slash dates are month-first (D3). For "01.07.20" day-first or month-first is not knowable,
        # so every valid reading is kept: the date is the range January–July 2020 and tenure gets a
        # minimum and a maximum (D3a).
        a, b, y = int(g["n3_a"]), int(g["n3_b"]), _year(g["n3_y"])
        month_first = 1 <= a <= 12 and 1 <= b <= 31
        if g["n3_sep"] == "/" and month_first:
            months = [a]
        else:
            months = sorted({mo for mo, day in ((a, b), (b, a)) if 1 <= mo <= 12 and 1 <= day <= 31})
        if not months:
            return None
        return DatePoint(month_index(y, months[0]), month_index(y, months[-1]), "day", text)
    if g["n2_m"]:
        return single(_year(g["n2_y"]), int(g["n2_m"]), "month")
    for n_key, y_key in (("q_n", "q_y"), ("q2_n", "q2_y"), ("q3_n", "q3_y")):
        if g[n_key]:
            y, first = int(g[y_key]), 3 * int(g[n_key]) - 2
            return DatePoint(month_index(y, first), month_index(y, first + 2), "season", text)
    if g["ongoing"]:
        return DatePoint(EVALUATION_MONTH, EVALUATION_MONTH, "ongoing", text)
    y = int(g["year"])
    return DatePoint(month_index(y, 1), month_index(y, 12), "year", text)


def _scan(text: str | None) -> list[tuple[re.Match[str], DatePoint]]:
    if not text:
        return []
    found = ((m, _point(m)) for m in _TOKEN_RE.finditer(text))
    return [(m, point) for m, point in found if point is not None]


def find_dates(text: str | None) -> list[DatePoint]:
    """All date tokens in `text`, in order."""
    return [point for _, point in _scan(text)]


def parse_date(text: str | None) -> DatePoint | None:
    """The first date in `text`, or None if there is none."""
    found = find_dates(text)
    return found[0] if found else None


# A single date written as an open range: "Mar 2021 –", "Since Mar 2021", "from 03/2021 to".
_OPEN_AFTER_RE = re.compile(rf"^\s*{_RANGE_SEP}\s*$", re.IGNORECASE)
_OPEN_BEFORE_RE = re.compile(r"\b(since|from|starting|started|began|beginning|as\s+of|effective)\W*$", re.IGNORECASE)
_TRAILING_PUNCT = " \t\n.,;:)("


def _open_ended(text: str, m: re.Match[str]) -> DatePoint | None:
    """An inferred ongoing end for an open-ended range (Rules: "or otherwise ongoing"; D5a)."""
    before, after = text[: m.start()], text[m.end():]
    if _OPEN_AFTER_RE.match(after.strip(_TRAILING_PUNCT)) and after.strip(_TRAILING_PUNCT):
        marker = after.strip()
    elif _OPEN_BEFORE_RE.search(before) and not after.strip(_TRAILING_PUNCT):
        marker = before.strip()
    else:
        return None
    return DatePoint(EVALUATION_MONTH, EVALUATION_MONTH, "ongoing", marker, inferred=True)


def split_range(text: str | None) -> tuple[DatePoint | None, DatePoint | None]:
    """Start and end of a range such as "Mar 2021 – Present" or "04/02/2018-05/27/2026"."""
    found = _scan(text)
    start = found[0][1] if found else None
    end = found[1][1] if len(found) > 1 else None
    if len(found) == 1 and start is not None and start.precision != "ongoing":
        end = _open_ended(text or "", found[0][0])
    return start, end


def date_ranges(text: str | None) -> list[tuple[int, int]]:
    """Character spans of every date range written in `text` ("Mar 2021 – Present", "2019-2021").

    Used to find where dated entries sit in a resume, independently of what the AI reported."""
    found = _scan(text)
    spans: list[tuple[int, int]] = []
    for (a, point), (b, _) in zip(found, found[1:]):
        if point.precision != "ongoing" and _OPEN_AFTER_RE.match((text or "")[a.end():b.start()]):
            spans.append((a.start(), b.end()))
    return spans


# --- tenure ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Tenure:
    months_min: int
    months_max: int
    status: TenureStatus
    flags: tuple[str, ...]
    start: DatePoint | None
    end: DatePoint | None

    @property
    def exact(self) -> bool:
        return self.status != "unknown" and self.months_min == self.months_max

    def display(self) -> str:
        """Calculated tenure, kept separate from the date text as written (Rules §9)."""
        if self.status == "unknown":
            return "unknown"
        if self.exact:
            return f"{self.months_min} months"
        return f"{self.months_min}–{self.months_max} months"


def compute_tenure(start: DatePoint | None, end: DatePoint | None) -> Tenure:
    """Elapsed calendar months for one job. Jobs are never added together (Rules §4)."""
    if start is None or end is None:
        return Tenure(0, 0, "unknown", (FLAG_MISSING_DATE,), start, end)
    if start.precision == "ongoing":
        return Tenure(0, 0, "unknown", (FLAG_START_ONGOING,), start, end)

    flags: list[str] = [FLAG_OPEN_ENDED] if end.inferred else []

    if start.earliest > EVALUATION_MONTH:
        return Tenure(0, 0, "excluded_by_tenure", (FLAG_NOT_STARTED,), start, end)

    start_earliest = start.earliest
    start_latest = min(start.latest, EVALUATION_MONTH)

    end_earliest, end_latest = end.earliest, end.latest
    if end_latest > EVALUATION_MONTH:
        if end.precision != "ongoing":
            flags.append(FLAG_END_CAPPED)
        end_latest = EVALUATION_MONTH
        end_earliest = min(end_earliest, EVALUATION_MONTH)

    if end_latest < start_earliest:
        return Tenure(0, 0, "unknown", (FLAG_END_BEFORE_START,), start, end)

    months_min = max(0, end_earliest - start_latest)
    months_max = end_latest - start_earliest

    if months_min >= MIN_TENURE_MONTHS:
        status: TenureStatus = "qualifies"
    elif months_max < MIN_TENURE_MONTHS:
        status = "excluded_by_tenure"
    else:
        status = "uncertain"
    return Tenure(months_min, months_max, status, tuple(flags), start, end)


def tenure_from_texts(
    start_text: str | None, end_text: str | None, date_excerpt: str | None = None
) -> Tenure:
    """Tenure from the extracted start/end text, falling back to the combined date excerpt."""
    start, end = parse_date(start_text), parse_date(end_text)
    if start is not None and end is None and not (end_text or "").strip():
        # The start field may hold the whole range ("Mar 2021 – Present", "Mar 2021 –").
        start, end = split_range(start_text)
    if start is None and end is not None and (start_text or "").strip():
        # A start month with no year takes it from the end: "May" + "October 2023" (D8).
        joined_start, joined_end = split_range(f"{start_text} – {end_text}")
        if joined_start is not None and joined_end is not None:
            start, end = joined_start, joined_end
    if (start is None or end is None) and date_excerpt:
        start, end = split_range(date_excerpt)
    return compute_tenure(start, end)


def tenure_from_range(text: str | None) -> Tenure:
    return compute_tenure(*split_range(text))


def education_in_progress(date_text: str | None) -> bool:
    """True if an education date ends after December 2026 or is ongoing (assumption D7)."""
    found = find_dates(date_text)
    if not found:
        return False
    last = found[-1]
    return last.precision == "ongoing" or last.earliest > EVALUATION_MONTH
