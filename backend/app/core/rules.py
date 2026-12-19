"""Constants taken from `docs/Scoring Rules – Excel & Cost Accountant.md`.

Pure data. No I/O, no environment reads, no LLM imports. Section references (§) point to the
Scoring Rules; assumption ids (R1, G4…) point to `docs/ASSUMPTIONS.md`.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

# ---------------------------------------------------------------------------------------------
# Evaluation date and tenure (§4)
# ---------------------------------------------------------------------------------------------

EVALUATION_DATE = date(2026, 12, 16)


def month_index(year: int, month: int) -> int:
    """Months since year 0, so that subtracting two indices gives elapsed calendar months."""
    return year * 12 + (month - 1)


EVALUATION_MONTH = month_index(EVALUATION_DATE.year, EVALUATION_DATE.month)  # December 2026
MIN_TENURE_MONTHS = 12  # "Exactly 12 months qualifies."

# ---------------------------------------------------------------------------------------------
# Ratings and points (§1, §3) — integer hundredths of a point to avoid float error (R7)
# ---------------------------------------------------------------------------------------------

Rating = Literal["Yes", "Maybe", "No"]
RATING_STRENGTH: dict[str, int] = {"No": 0, "Maybe": 1, "Yes": 2}

Criterion = Literal["materials_invoicing", "ar_follow_through", "payroll", "vendor_ap"]

POINTS: dict[str, dict[str, int]] = {
    "materials_invoicing": {"Yes": 6500, "Maybe": 3250, "No": 0},
    "ar_follow_through": {"Yes": 1000, "Maybe": 500, "No": 0},
    "payroll": {"Yes": 2500, "Maybe": 1250, "No": 0},
    # Displayed but never scored (§2).
    "vendor_ap": {"Yes": 0, "Maybe": 0, "No": 0},
}

CRITERION_LABELS: dict[str, str] = {
    "materials_invoicing": "Customer materials invoicing",
    "ar_follow_through": "AR follow-through",
    "payroll": "Payroll",
    "vendor_ap": "Vendor AP",
}

MAX_AR_SCORE = 7500
MAX_TOTAL = 10000

# ---------------------------------------------------------------------------------------------
# Extraction vocabulary — the tags the LLM may emit. Facts only, never ratings.
# ---------------------------------------------------------------------------------------------

DutyCategory = Literal[
    "customer_invoicing",
    "customer_account_reconciliation",
    "cash_application",
    "collections",
    "gl_or_bank_reconciliation",
    "payroll_processing",
    "payroll_adjacent",
    "vendor_ap",
    "other",
]
InvoiceSubject = Literal[
    "materials", "mixed_with_materials", "labor_only", "service_only", "rent_only", "unclear"
]
AccountSide = Literal["customer", "vendor", "unclear"]
Involvement = Literal["personal", "oversight", "unclear"]
SourceSectionType = Literal["job_duty", "skills_list", "summary", "project", "other"]

DegreeLevel = Literal["bachelor", "master", "associate", "doctorate", "certificate", "other", "unknown"]
DegreeStatus = Literal["completed", "expected", "unknown"]

ExcelTechnique = Literal[
    "pivot_tables",
    "vlookup",
    "xlookup",
    "index_match",
    "power_query",
    "power_pivot",
    "vba_macros",
    "substantiated_workflow",
    "generic_mention",
    "states_no_excel",
]

MATERIALS_SUBJECTS = frozenset({"materials", "mixed_with_materials"})
NON_MATERIALS_SUBJECTS = frozenset({"labor_only", "service_only", "rent_only"})
AR_CATEGORIES = frozenset({"customer_account_reconciliation", "cash_application", "collections"})

# Degree levels that count as a "documented degree" for the mismatch test (G4).
DEGREE_LEVELS = frozenset({"bachelor", "master", "associate", "doctorate"})

# ---------------------------------------------------------------------------------------------
# Gates (§7)
# ---------------------------------------------------------------------------------------------

GateStatus = Literal["Met", "Unverified", "Documented mismatch"]

LOOKUP_TECHNIQUES = frozenset({"vlookup", "xlookup", "index_match"})
# Each alone meets the Excel gate (Power Pivot and VBA/macros: assumption G5).
STANDALONE_EXCEL_TECHNIQUES = frozenset(
    {"power_query", "power_pivot", "vba_macros", "substantiated_workflow"}
)
ASSUMPTION_G5_TECHNIQUES = frozenset({"power_pivot", "vba_macros"})

# ---------------------------------------------------------------------------------------------
# Explanation templates. Every Maybe carries a missing fact (§3).
# ---------------------------------------------------------------------------------------------

MISSING_MATERIALS = "unclear whether invoices included materials or covered labor/services only"
MISSING_PERSONAL_INVOICING = "unclear whether the candidate personally prepared or issued the invoices"
MISSING_CUSTOMER_SIDE = "unclear whether the reconciliations covered customer accounts"
MISSING_AR_HANDS_ON = "hands-on involvement unclear"
MISSING_PAYROLL_HANDS_ON = "no clear hands-on payroll processing"
MISSING_AP_INVOLVEMENT = "unclear whether the candidate personally performed vendor AP work"

NOTE_INVOICING_OVERSIGHT = (
    "oversight of invoicing only; the rules require that the candidate personally prepared, "
    "processed or issued the invoices"
)
NOTE_NON_MATERIALS = "invoicing described as labor-, service- or rent-only, which earns 0"
NOTE_VENDOR_RECONCILIATION = "reconciliation of vendor accounts is accounts payable, not AR"

FLAG_ACCOUNTING_MASTERS = "accounting master's, non-accounting bachelor's – human review"
FLAG_EXCEL_CONTRADICTION = "contradictory Excel statements – human review"
FLAG_EXCEL_WORKFLOW_ONLY = (
    "Advanced Excel gate met only by a described Excel build, with no named technique – human review"
)
FLAG_GRADUATION_EVALUATION_MONTH = "degree completion dated December 2026, the evaluation month – check it was completed by December 16"
