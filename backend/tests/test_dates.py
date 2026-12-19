import pytest

from app.core.dates import (
    FLAG_END_BEFORE_START,
    FLAG_END_CAPPED,
    FLAG_MISSING_DATE,
    FLAG_NOT_STARTED,
    education_in_progress,
    find_dates,
    parse_date,
    tenure_from_range,
    tenure_from_texts,
)
from app.core.rules import EVALUATION_MONTH, month_index

# --- PRD §5 required table -------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, months_min, months_max, status",
    [
        ("Apr 2026 – Nov 2026", 7, 7, "excluded_by_tenure"),  # Scoring Rules example
        ("Jan 2024 – Jan 2025", 12, 12, "qualifies"),  # Scoring Rules example, exactly 12
        ("Mar 2021 – Present", 69, 69, "qualifies"),  # Scoring Rules example
        ("Jan 2024 – Dec 2024", 11, 11, "excluded_by_tenure"),
        ("03/2019 – PRESENT", 93, 93, "qualifies"),
        ("1/2024 – Present", 35, 35, "qualifies"),
        ("04/02/2018 – 05/27/2026", 97, 97, "qualifies"),
        ("04/02/2018-05/27/2026", 97, 97, "qualifies"),
        ("November 1, 2023 – Present", 37, 37, "qualifies"),
        ("2020 – 2022", 13, 35, "qualifies"),
        ("2021 – 2022", 1, 23, "uncertain"),
        ("2022 – 2022", 0, 11, "excluded_by_tenure"),
        ("2022-2022", 0, 11, "excluded_by_tenure"),
        ("2025 – Present", 12, 23, "qualifies"),
        ("2026 – Present", 0, 11, "excluded_by_tenure"),
        ("2022-Current", 48, 59, "qualifies"),  # Dec 2022→Dec 2026 = 48; Jan 2022→Dec 2026 = 59
    ],
)
def test_prd_tenure_table(text, months_min, months_max, status):
    t = tenure_from_range(text)
    assert (t.months_min, t.months_max, t.status) == (months_min, months_max, status)


def test_end_after_evaluation_date_is_capped_and_flagged():
    t = tenure_from_range("Aug 2025 – Aug 2027")
    assert (t.months_min, t.months_max, t.status) == (16, 16, "qualifies")
    assert FLAG_END_CAPPED in t.flags


def test_job_not_started_is_flagged():
    t = tenure_from_range("Jan 2027 – Present")
    assert t.months_max == 0
    assert t.status == "excluded_by_tenure"
    assert FLAG_NOT_STARTED in t.flags


def test_end_before_start_is_unknown():
    t = tenure_from_range("Jun 2024 – Mar 2023")
    assert t.status == "unknown"
    assert FLAG_END_BEFORE_START in t.flags


@pytest.mark.parametrize("text", ["garbage", "", None, "Present", "Mar 2021"])
def test_garbage_or_incomplete_is_unknown(text):
    t = tenure_from_range(text)
    assert t.status == "unknown"
    assert t.flags


def test_ongoing_start_is_unknown():
    assert tenure_from_texts("Present", "Mar 2024").status == "unknown"


# --- Parsing formats -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, year, month, precision",
    [
        ("Mar 2021", 2021, 3, "month"),
        ("March 2021", 2021, 3, "month"),
        ("Mar. 2021", 2021, 3, "month"),
        ("Sept 2021", 2021, 9, "month"),
        ("SEPTEMBER 2021", 2021, 9, "month"),
        ("Mar, 2021", 2021, 3, "month"),
        ("03/2021", 2021, 3, "month"),
        ("3/2021", 2021, 3, "month"),
        ("2021-03", 2021, 3, "month"),
        ("04/02/2018", 2018, 4, "day"),  # US order (assumption D3)
        ("November 1, 2023", 2023, 11, "day"),
        ("Nov 1st 2023", 2023, 11, "day"),
        ("1 November 2023", 2023, 11, "day"),
    ],
)
def test_single_month_formats(text, year, month, precision):
    p = parse_date(text)
    assert p is not None
    assert p.earliest == p.latest == month_index(year, month)
    assert p.precision == precision


@pytest.mark.parametrize("word", ["Present", "PRESENT", "present", "Current", "current", "Now",
                                  "Today", "To date", "Ongoing", "Currently"])
def test_ongoing_words_mean_december_2026(word):
    p = parse_date(word)
    assert p is not None and p.precision == "ongoing"
    assert p.earliest == p.latest == EVALUATION_MONTH == month_index(2026, 12)


def test_year_only_is_a_range_of_months():
    p = parse_date("2021")
    assert (p.earliest, p.latest, p.precision) == (month_index(2021, 1), month_index(2021, 12), "year")


@pytest.mark.parametrize(
    "text, first, last",
    [
        ("Spring 2021", 3, 5),
        ("Summer 2021", 6, 8),
        ("Fall 2021", 9, 11),
        ("Autumn 2021", 9, 11),
        ("Winter 2021", 1, 3),  # assumption D4 (user Q5): Jan–Mar of the named year
    ],
)
def test_seasons(text, first, last):
    p = parse_date(text)
    assert (p.earliest, p.latest, p.precision) == (month_index(2021, first), month_index(2021, last), "season")


def test_season_range():
    dates = find_dates("Fall 2026-Spring 2027")
    assert [d.precision for d in dates] == ["season", "season"]


def test_month_word_inside_other_words_is_not_a_date():
    assert parse_date("Mayor of Marchtown") is None


def test_matched_text_is_kept_as_written():
    assert [d.text for d in find_dates("Mar. 2021 – PRESENT")] == ["Mar. 2021", "PRESENT"]


def test_tenure_from_separate_fields_and_fallbacks():
    assert tenure_from_texts("Mar 2021", "Present").months_min == 69
    # Whole range put in the start field.
    assert tenure_from_texts("Mar 2021 – Present", None).months_min == 69
    # Fields missing, date excerpt present.
    assert tenure_from_texts(None, None, "Jan 2024 – Jan 2025").months_min == 12
    t = tenure_from_texts(None, None, None)
    assert t.status == "unknown" and FLAG_MISSING_DATE in t.flags


def test_display_keeps_calculation_separate():
    assert tenure_from_range("Mar 2021 – Present").display() == "69 months"
    assert tenure_from_range("2021 – 2022").display() == "1–23 months"
    assert tenure_from_range("junk").display() == "unknown"


# --- Education status (assumption D7) ---------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("May 2027", True),
        ("Expected May 2027", True),
        ("2023 – 2027", True),
        ("2022 – Present", True),
        ("Dec 2026", False),
        ("May 2019", False),
        ("2015 – 2019", False),
        (None, False),
        ("", False),
    ],
)
def test_education_in_progress(text, expected):
    assert education_in_progress(text) is expected
