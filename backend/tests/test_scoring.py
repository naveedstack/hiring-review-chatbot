import dataclasses
import itertools

import pytest

from app.core import rules
from app.core.scoring import (
    RATERS,
    CandidateFacts,
    DutyFact,
    EducationFact,
    ExcelFact,
    JobFact,
    degree_gate,
    excel_gate,
    format_points,
    score_candidate,
)

# --- builders ---------------------------------------------------------------------------------

LONG = ("Mar 2021", "Present")  # 69 months
LONG_OLDER = ("Jan 2015", "Dec 2020")  # 71 months
SHORT = ("Jan 2024", "Sep 2024")  # 8 months
UNCERTAIN = ("2021", "2022")  # 1–23 months


def duty(category, involvement="personal", subject=None, side=None, source="job_duty", excerpt=None):
    return DutyFact(
        category=category,
        involvement=involvement,
        source_section_type=source,
        excerpt=excerpt or f"{category} {involvement} {subject} {side}",
        invoice_subject=subject,
        account_side=side,
        section="PROFESSIONAL EXPERIENCE",
        page=1,
    )


def job(*duties, dates=LONG, title="Accountant", employer="Acme Metals"):
    return JobFact(employer=employer, title=title, start_text=dates[0], end_text=dates[1],
                   duties=tuple(duties))


def facts(*jobs, education=(), excel=(), unattached=()):
    return CandidateFacts(jobs=tuple(jobs), education=tuple(education), excel=tuple(excel),
                          unattached_duties=tuple(unattached))


def score(*duties, dates=LONG):
    return score_candidate(facts(job(*duties, dates=dates)))


# --- Customer materials invoicing (§1; R1, R2) -----------------------------------------------


@pytest.mark.parametrize("subject", ["materials", "mixed_with_materials"])
def test_invoicing_materials_personal_is_yes(subject):
    r = score(duty("customer_invoicing", "personal", subject)).materials_invoicing
    assert (r.rating, r.points, r.missing_facts) == ("Yes", 6500, ())
    assert r.support is not None and r.support.section == "PROFESSIONAL EXPERIENCE"


def test_invoicing_unclear_subject_personal_is_maybe_with_missing_fact():
    r = score(duty("customer_invoicing", "personal", "unclear")).materials_invoicing
    assert (r.rating, r.points) == ("Maybe", 3250)
    assert r.missing_facts == (rules.MISSING_MATERIALS,)


def test_invoicing_subject_not_tagged_counts_as_unclear():
    r = score(duty("customer_invoicing", "personal", None)).materials_invoicing
    assert r.rating == "Maybe" and rules.MISSING_MATERIALS in r.missing_facts


@pytest.mark.parametrize("subject", ["materials", "mixed_with_materials"])
def test_invoicing_materials_unclear_involvement_is_maybe(subject):
    # e.g. "Responsible for customer billing of steel products" (user Q2)
    r = score(duty("customer_invoicing", "unclear", subject)).materials_invoicing
    assert (r.rating, r.points) == ("Maybe", 3250)
    assert r.missing_facts == (rules.MISSING_PERSONAL_INVOICING,)


def test_invoicing_unclear_subject_and_involvement_is_one_maybe_with_both_facts():
    r = score(duty("customer_invoicing", "unclear", "unclear")).materials_invoicing
    assert (r.rating, r.points) == ("Maybe", 3250)
    assert set(r.missing_facts) == {rules.MISSING_MATERIALS, rules.MISSING_PERSONAL_INVOICING}


@pytest.mark.parametrize("subject", ["materials", "mixed_with_materials", "unclear"])
def test_invoicing_clear_oversight_is_no(subject):
    # e.g. "Supervised a 3-person billing team" (user Q2)
    r = score(duty("customer_invoicing", "oversight", subject)).materials_invoicing
    assert (r.rating, r.points) == ("No", 0)
    assert any(c.reason == rules.NOTE_INVOICING_OVERSIGHT for c in r.considered)
    assert "personally" in r.explanation


@pytest.mark.parametrize("subject", ["labor_only", "service_only", "rent_only"])
def test_invoicing_labor_service_rent_only_is_no(subject):
    r = score(duty("customer_invoicing", "personal", subject)).materials_invoicing
    assert (r.rating, r.points) == ("No", 0)


def test_no_invoicing_is_no():
    assert score(duty("payroll_processing")).materials_invoicing.rating == "No"


def test_title_alone_never_establishes_invoicing():
    s = score_candidate(facts(job(title="Billing Specialist", employer="Steel Supply Co")))
    assert s.materials_invoicing.rating == "No"


def test_vendor_invoices_are_not_customer_invoicing():
    assert score(duty("vendor_ap")).materials_invoicing.rating == "No"


# --- AR follow-through (§1; R3) --------------------------------------------------------------


@pytest.mark.parametrize("category", ["cash_application", "collections"])
def test_cash_application_or_collections_personal_is_yes(category):
    r = score(duty(category)).ar_follow_through
    assert (r.rating, r.points) == ("Yes", 1000)


def test_customer_reconciliation_personal_is_yes():
    r = score(duty("customer_account_reconciliation", side="customer")).ar_follow_through
    assert (r.rating, r.points) == ("Yes", 1000)


@pytest.mark.parametrize("side", ["unclear", None])
def test_reconciliation_side_unclear_is_maybe(side):
    r = score(duty("customer_account_reconciliation", side=side)).ar_follow_through
    assert (r.rating, r.points) == ("Maybe", 500)
    assert r.missing_facts == (rules.MISSING_CUSTOMER_SIDE,)


@pytest.mark.parametrize("involvement", ["oversight", "unclear"])
def test_ar_without_clear_hands_on_is_maybe(involvement):
    for d in (duty("cash_application", involvement),
              duty("customer_account_reconciliation", involvement, side="customer")):
        r = score(d).ar_follow_through
        assert (r.rating, r.points) == ("Maybe", 500)
        assert rules.MISSING_AR_HANDS_ON in r.missing_facts


def test_vendor_reconciliation_is_not_ar():
    assert score(duty("customer_account_reconciliation", side="vendor")).ar_follow_through.rating == "No"


def test_gl_or_bank_reconciliation_alone_is_ar_no():
    assert score(duty("gl_or_bank_reconciliation")).ar_follow_through.rating == "No"


def test_vendor_ap_alone_is_ar_no():
    assert score(duty("vendor_ap")).ar_follow_through.rating == "No"


# --- Payroll (§1; R4) ------------------------------------------------------------------------


def test_payroll_processing_personal_is_yes():
    r = score(duty("payroll_processing")).payroll
    assert (r.rating, r.points) == ("Yes", 2500)


@pytest.mark.parametrize("involvement", ["oversight", "unclear"])
def test_payroll_oversight_is_maybe(involvement):
    r = score(duty("payroll_processing", involvement)).payroll
    assert (r.rating, r.points, r.missing_facts) == ("Maybe", 1250, (rules.MISSING_PAYROLL_HANDS_ON,))


def test_payroll_adjacent_is_maybe():
    r = score(duty("payroll_adjacent")).payroll
    assert (r.rating, r.points, r.missing_facts) == ("Maybe", 1250, (rules.MISSING_PAYROLL_HANDS_ON,))


def test_no_payroll_is_no():
    assert score(duty("collections")).payroll.rating == "No"


# --- Vendor AP (§2; R5) ----------------------------------------------------------------------


@pytest.mark.parametrize("involvement, rating", [("personal", "Yes"), ("oversight", "Yes"), ("unclear", "Maybe")])
def test_vendor_ap_ratings_and_zero_points(involvement, rating):
    s = score(duty("vendor_ap", involvement))
    assert s.vendor_ap.rating == rating
    assert s.vendor_ap.points == 0
    assert s.total == 0


def test_vendor_ap_yes_adds_nothing_to_total():
    base = score(duty("customer_invoicing", subject="materials"))
    with_ap = score(duty("customer_invoicing", subject="materials"), duty("vendor_ap"))
    assert with_ap.vendor_ap.rating == "Yes"
    assert with_ap.total == base.total == 6500


def test_vendor_ap_uses_the_12_month_rule():
    assert score(duty("vendor_ap"), dates=SHORT).vendor_ap.rating == "No"


# --- Combining evidence and tenure (§4, §5) --------------------------------------------------


def test_yes_and_maybe_across_two_jobs_gives_yes():
    s = score_candidate(facts(
        job(duty("customer_invoicing", subject="unclear"), dates=LONG, employer="A"),
        job(duty("customer_invoicing", subject="materials"), dates=LONG_OLDER, employer="B"),
    ))
    assert s.materials_invoicing.rating == "Yes"
    assert s.materials_invoicing.support.employer == "B"


def test_two_yes_jobs_do_not_stack():
    s = score_candidate(facts(
        job(duty("customer_invoicing", subject="materials"), dates=LONG),
        job(duty("customer_invoicing", subject="materials"), dates=LONG_OLDER),
    ))
    assert s.materials_invoicing.points == 6500
    assert s.ar_score == 6500


def test_cited_job_tie_break_longer_tenure_then_recency():
    longer = score_candidate(facts(
        job(duty("collections"), dates=("Jan 2023", "Present"), employer="Shorter"),  # 47
        job(duty("collections"), dates=("Jan 2010", "Dec 2020"), employer="Longer"),  # 131
    ))
    assert longer.ar_follow_through.support.employer == "Longer"
    recent = score_candidate(facts(
        job(duty("collections"), dates=("Jan 2010", "Jan 2012"), employer="Older"),
        job(duty("collections"), dates=("Jan 2020", "Jan 2022"), employer="Recent"),
    ))
    assert recent.ar_follow_through.support.employer == "Recent"


def test_yes_only_in_short_job_is_excluded_by_tenure():
    r = score(duty("customer_invoicing", subject="materials"), dates=SHORT).materials_invoicing
    assert (r.rating, r.points) == ("No", 0)
    [c] = r.considered
    assert c.status == "excluded_by_tenure" and c.would_rate == "Yes"
    assert "excluded by tenure" in c.reason
    assert "excluded by tenure" in r.explanation


def test_short_jobs_are_never_added_together():
    s = score_candidate(facts(
        job(duty("customer_invoicing", subject="materials"), dates=("Jan 2023", "Jul 2023")),
        job(duty("customer_invoicing", subject="materials"), dates=("Aug 2023", "Feb 2024")),
    ))
    assert s.materials_invoicing.rating == "No"


def test_exactly_12_months_qualifies():
    assert score(duty("collections"), dates=("Jan 2024", "Jan 2025")).ar_follow_through.rating == "Yes"


def test_uncertain_tenure_earns_nothing_and_needs_review():
    s = score(duty("customer_invoicing", subject="materials"), dates=UNCERTAIN)
    assert s.materials_invoicing.rating == "No"
    assert s.materials_invoicing.considered[0].status == "tenure_uncertain"
    assert s.needs_review
    assert any("uncertain tenure" in r for r in s.review_reasons)


def test_invoicing_only_in_skills_scores_zero():
    s = score(duty("customer_invoicing", subject="materials", source="skills_list"))
    assert s.materials_invoicing.rating == "No"
    assert s.materials_invoicing.considered[0].status == "not_tied_to_job"


def test_unattached_skills_duties_score_zero():
    # e.g. a Skills sidebar listing "Cash Application, Collections"
    s = score_candidate(facts(unattached=[duty("cash_application", source="skills_list"),
                                          duty("collections", source="skills_list")]))
    assert s.ar_follow_through.rating == "No"
    assert {c.status for c in s.ar_follow_through.considered} == {"not_tied_to_job"}


def test_dates_as_written_kept_separate_from_calculated_tenure():
    s = score(duty("collections"))
    ref = s.ar_follow_through.support
    assert ref.dates_as_written == "Mar 2021 – Present"
    assert ref.calculated_tenure == "69 months"
    assert s.jobs[0].tenure.months_min == 69


# --- Every Maybe carries a missing fact (§3) -------------------------------------------------


def test_every_maybe_has_a_missing_fact():
    categories = list(rules.DutyCategory.__args__)
    subjects = [None, *rules.InvoiceSubject.__args__]
    sides = [None, *rules.AccountSide.__args__]
    involvements = list(rules.Involvement.__args__)
    for cat, subj, side, inv in itertools.product(categories, subjects, sides, involvements):
        d = duty(cat, inv, subj, side)
        for name, rate in RATERS.items():
            result = rate(d)
            if result and result[0] == "Maybe":
                assert result[1], f"{name} Maybe without missing fact for {d}"
            if result and result[0] == "Yes":
                assert not result[1]


# --- Totals (§6) -----------------------------------------------------------------------------


def test_total_67_50():
    s = score(duty("customer_invoicing", subject="unclear"), duty("collections"), duty("payroll_processing"))
    assert (s.materials_invoicing.points, s.ar_follow_through.points, s.payroll.points) == (3250, 1000, 2500)
    assert s.ar_score == 4250
    assert format_points(s.total) == "67.50"


def test_total_100_00():
    s = score(duty("customer_invoicing", subject="materials"), duty("cash_application"),
              duty("payroll_processing"), duty("vendor_ap"))
    assert s.ar_score == rules.MAX_AR_SCORE
    assert format_points(s.total) == "100.00"


def test_total_0_00():
    assert format_points(score_candidate(facts()).total) == "0.00"


@pytest.mark.parametrize("h, text", [(0, "0.00"), (500, "5.00"), (1250, "12.50"), (3250, "32.50"),
                                     (6750, "67.50"), (10000, "100.00"), (5, "0.05")])
def test_format_points(h, text):
    assert format_points(h) == text


# --- Degree gate (§7; G1–G4b, user Q3) --------------------------------------------------------


def edu(degree_text, level="bachelor", major=None, conc=None, minor=None, status="completed", date=None):
    return EducationFact(degree_text=degree_text, level=level, major_text=major, concentration_text=conc,
                         minor_text=minor, status=status, date_text=date, excerpt=degree_text,
                         section="EDUCATION", page=1)


@pytest.mark.parametrize("e", [
    edu("B.S. in Accounting", major="Accounting"),
    edu("B.A. in Business Administration, Concentration in Accounting", major="Business Administration",
        conc="Accounting"),
    edu("B.S. Accounting and Finance", major="Accounting and Finance"),
    edu("B.S. Finance & Accounting (double major)", major="Finance & Accounting"),
    edu("Bachelor of Accountancy", major="Accountancy"),
    edu("Bachelor of Science in Accounting"),  # field read from degree name (G4b)
    # The Rules' own example, when the AI leaves the concentration field empty.
    edu("B.A. in Business Administration, Concentration in Accounting"),
    edu("B.A. in Business Administration, Concentration in Accounting", major="Business Administration"),
    edu("BBA, Major: Accounting"),
    edu("Bachelor of Science, Accounting"),
    edu("Bachelor of Business Administration, Accounting and Finance"),
])
def test_degree_met(e):
    assert degree_gate((e,)).status == "Met"


@pytest.mark.parametrize("education", [
    [edu("B.S. in Finance", major="Finance")],
    [edu("B.S. in Finance, Minor in Accounting", major="Finance", minor="Accounting")],
    [edu("B.S. Finance, Minor in Accounting")],  # minor stripped from the degree name
    [edu("MBA", level="master")],  # user Q3: MBA-only is a mismatch
    [edu("Associate of Applied Business", level="associate", major="Business")],  # user Q3
    [edu("B.S. Finance", major="Finance"), edu("Accounting Certificate", level="certificate")],
    [edu("B.S. Finance", major="Finance"), edu("MBA", level="master", status="expected")],
])
def test_degree_documented_mismatch(education):
    assert degree_gate(tuple(education)).status == "Documented mismatch"


def test_associate_in_accounting_only_is_unverified():
    g = degree_gate((edu("A.A.S. Accounting", level="associate", major="Accounting"),))
    assert g.status == "Unverified" and "not a completed bachelor's" in g.reason


def test_non_accounting_bachelor_plus_accounting_master_is_unverified_and_flagged():
    g = degree_gate((edu("B.S. Finance", major="Finance"),
                     edu("M.S. Accounting", level="master", major="Accounting")))
    assert g.status == "Unverified"
    assert g.flags == (rules.FLAG_ACCOUNTING_MASTERS,)


@pytest.mark.parametrize("e", [
    edu("B.S. Accounting", major="Accounting", status="expected"),
    edu("B.S. Accounting", major="Accounting", status="unknown", date="May 2027"),
    edu("B.S. Accounting", major="Accounting", status="completed", date="2023 – Present"),
])
def test_expected_accounting_bachelor_is_unverified(e):
    assert degree_gate((e,)).status == "Unverified"


def test_expected_accounting_bachelor_with_completed_other_degree_is_unverified():
    g = degree_gate((edu("B.S. Accounting", major="Accounting", status="expected"),
                     edu("A.A. Business", level="associate", major="Business")))
    assert g.status == "Unverified"


@pytest.mark.parametrize("education, reason_part", [
    ([], "No degree information"),
    ([edu("Bachelor of Science")], "unclear"),
    ([edu("Associate of Arts", level="associate")], "unclear"),
    ([edu("B.S. Finance", major="Finance", status="expected")], "unclear"),
    ([edu("Accounting Certificate", level="certificate")], "unclear"),
])
def test_degree_unverified(education, reason_part):
    g = degree_gate(tuple(education))
    assert g.status == "Unverified" and reason_part in g.reason


def test_unknown_status_with_past_date_counts_as_completed():
    assert degree_gate((edu("B.S. Accounting", major="Accounting", status="unknown", date="May 2019"),)).status == "Met"


# --- Excel gate (§7; G5–G7, user Q4) ----------------------------------------------------------


def xl(*techniques):
    return tuple(ExcelFact(t, f"excerpt {t}", "SKILLS", 1) for t in techniques)


@pytest.mark.parametrize("techniques, only_g5", [
    (("pivot_tables", "vlookup"), False),
    (("pivot_tables", "xlookup"), False),
    (("pivot_tables", "index_match"), False),
    (("power_query",), False),
    (("substantiated_workflow",), False),
    (("power_pivot",), True),
    (("vba_macros",), True),
    (("power_pivot", "vba_macros", "generic_mention"), True),
    (("pivot_tables", "vlookup", "vba_macros"), False),
    (("power_query", "vba_macros"), False),
])
def test_excel_met(techniques, only_g5):
    g = excel_gate(xl(*techniques))
    assert g.status == "Met"
    assert g.met_only_by_assumption_g5 is only_g5


@pytest.mark.parametrize("techniques", [(), ("generic_mention",), ("pivot_tables",), ("vlookup",),
                                        ("pivot_tables", "generic_mention"), ("vlookup", "xlookup")])
def test_excel_unverified(techniques):
    assert excel_gate(xl(*techniques)).status == "Unverified"


@pytest.mark.parametrize("techniques", [("states_no_excel",), ("states_no_excel", "generic_mention")])
def test_excel_documented_mismatch(techniques):
    assert excel_gate(xl(*techniques)).status == "Documented mismatch"


def test_excel_contradiction_is_unverified_and_flagged():
    g = excel_gate(xl("power_query", "states_no_excel"))
    assert g.status == "Unverified" and g.flags == (rules.FLAG_EXCEL_CONTRADICTION,)


# --- Candidate level --------------------------------------------------------------------------


def test_both_gates_met_and_review_flags():
    s = score_candidate(facts(education=[edu("B.S. Accounting", major="Accounting")],
                              excel=xl("pivot_tables", "vlookup")))
    assert s.both_gates_met and not s.needs_review
    s2 = score_candidate(facts(education=[edu("B.S. Accounting", major="Accounting")],
                               excel=xl("generic_mention")))
    assert not s2.both_gates_met and s2.needs_review


def test_scoring_inputs_have_no_personal_detail_fields():
    banned = {"name", "candidate_name", "age", "birth", "gender", "sex", "photo", "nationality",
              "ethnicity", "race", "religion", "marital", "address", "visa", "citizenship"}
    for cls in (CandidateFacts, JobFact, DutyFact, EducationFact, ExcelFact):
        words = {w for f in dataclasses.fields(cls) for w in f.name.split("_")}
        assert not (words & banned), (cls, words & banned)


def test_letter_spaced_accounting_degree_is_met():
    # "B . S : A C C O U N T I N G" as printed in a letter-spaced resume design
    g = degree_gate((edu("B . S : A C C O U N T I N G", major="A C C O U N T I N G", date="May 2025"),))
    assert g.status == "Met"
    assert degree_gate((edu("B . S : F I N A N C E", major="F I N A N C E"),)).status == "Documented mismatch"


@pytest.mark.parametrize("e", [
    edu("BBA", major="Finance, Minor in Accounting"),  # a minor written inside the major field (G3)
    edu("BBA in Finance", major="Minor in Accounting"),
    edu("B.S. Finance, Accounting Club President"),  # not a field of study
])
def test_accounting_minor_or_club_never_meets_the_degree_gate(e):
    assert degree_gate((e,)).status != "Met"


@pytest.mark.parametrize("techniques, flagged", [
    (("substantiated_workflow",), True),
    (("substantiated_workflow", "generic_mention"), True),
    (("substantiated_workflow", "pivot_tables"), True),  # one technique alone would not meet the gate
    (("substantiated_workflow", "power_query"), False),
    (("substantiated_workflow", "pivot_tables", "vlookup"), False),
    (("power_query",), False),
])
def test_excel_gate_met_only_by_a_described_build_is_flagged(techniques, flagged):
    g = excel_gate(xl(*techniques))
    assert g.status == "Met"
    assert g.flags == ((rules.FLAG_EXCEL_WORKFLOW_ONLY,) if flagged else ())


def test_job_with_two_digit_year_dates_and_continuing_is_scored():
    # Found on the full run: a resume scored 0.00 because every date was written this way.
    s = score(duty("payroll_processing"), duty("customer_invoicing", "personal", "unclear"),
              dates=("01.07.20", "Continuing"))
    assert (s.payroll.rating, s.materials_invoicing.rating) == ("Yes", "Maybe")
    assert format_points(s.total) == "57.50"
    assert s.jobs[0].tenure.display() == "77–83 months"  # January or July 2020 → December 2026
