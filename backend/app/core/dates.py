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


@dataclass(frozen=True)
class DatePoint:
    earliest: int
    latest: int
    precision: Precision
    text: str  # the matched text, exactly as written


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

# Seasons (assumption D4): Winter YYYY = Jan–Mar of YYYY.
_SEASONS = {"spring": (3, 5), "summer": (6, 8), "fall": (9, 11), "autumn": (9, 11), "winter": (1, 3)}

# Alternatives are tried in order at each position, so longer forms come first.
_TOKEN_RE = re.compile(
    "|".join(
        [
            rf"(?P<mdy_name_m>{_MONTH})\.?\s+(?P<mdy_name_d>{_DD})(?:st|nd|rd|th)?,?\s+(?P<mdy_name_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<dmy_name_d>{_DD})\s+(?P<dmy_name_m>{_MONTH})\.?,?\s+(?P<dmy_name_y>{_YYYY})(?!\d)",
            rf"(?P<my_name_m>{_MONTH})\.?,?\s*(?:of\s+)?(?P<my_name_y>{_YYYY}|['’]\d{{2}})(?!\d)",
            rf"\b(?P<season>spring|summer|fall|autumn|winter)\s*,?\s*(?P<season_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<iso_ymd_y>{_YYYY})-(?P<iso_ymd_m>{_MM})-(?P<iso_ymd_d>{_DD})(?!\d)",
            rf"(?<!\d)(?P<mdy_m>{_MM}){_SEP}(?P<mdy_d>{_DD}){_SEP}(?P<mdy_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<my_m>{_MM}){_SEP}(?P<my_y>{_YYYY})(?!\d)",
            rf"(?<!\d)(?P<iso_ym_y>{_YYYY})-(?P<iso_ym_m>{_MM})(?!\d)",
            r"\b(?P<ongoing>present|current(?:ly)?|now|today|to\s+date|till\s+date|ongoing)\b",
            rf"(?<!\d)(?P<year>{_YYYY})(?!\d)",
        ]
    ),
    re.IGNORECASE,
)


def _year(text: str) -> int:
    text = text.lstrip("'’")
    return 2000 + int(text) if len(text) == 2 else int(text)


def _month_from_name(name: str) -> int:
    return _MONTHS[name[:3].lower()]


def _point(m: re.Match[str]) -> DatePoint:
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
    if g["ongoing"]:
        return DatePoint(EVALUATION_MONTH, EVALUATION_MONTH, "ongoing", text)
    y = int(g["year"])
    return DatePoint(month_index(y, 1), month_index(y, 12), "year", text)


def find_dates(text: str | None) -> list[DatePoint]:
    """All date tokens in `text`, in order."""
    if not text:
        return []
    return [_point(m) for m in _TOKEN_RE.finditer(text)]


def parse_date(text: str | None) -> DatePoint | None:
    """The first date in `text`, or None if there is none."""
    found = find_dates(text)
    return found[0] if found else None


def split_range(text: str | None) -> tuple[DatePoint | None, DatePoint | None]:
    """Start and end of a range such as "Mar 2021 – Present" or "04/02/2018-05/27/2026"."""
    found = find_dates(text)
    start = found[0] if found else None
    end = found[1] if len(found) > 1 else None
    return start, end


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

    flags: list[str] = []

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
    if start is not None and end is None and not end_text:
        # The start field may hold the whole range ("Mar 2021 – Present").
        start, end = split_range(start_text)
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
