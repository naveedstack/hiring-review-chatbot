"""Excel export: one workbook with three tabs, Ranking, Evidence and Scoring Rules.

Nothing here rates, scores or ranks. `build_workbook` only lays out values that scoring.py and
ranking.py already decided (handed over by `services.views.export_data`). The Scoring Rules tab
quotes `docs/Scoring Rules – Excel & Cost Accountant.md` word for word; a test compares the two.

Resume text is untrusted, and so are file names and candidate names. Every string is written as a
text cell, so text that starts with "=" can never become a formula (docs/ASSUMPTIONS.md X2).
"""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.core import rules

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SHEET_RANKING, SHEET_EVIDENCE, SHEET_RULES = "Ranking", "Evidence", "Scoring Rules"

_MAX_CELL_CHARS = 32767  # Excel's limit for one cell
_POINTS_FORMAT = "0.00"  # totals to two decimal places (Rules §6)
_TITLE_FONT = Font(bold=True, size=14)
_BOLD = Font(bold=True)
_HEADER_FONT = Font(bold=True, color="FFFFFF")
_HEADER_FILL = PatternFill("solid", start_color="1E3A8A")
_WRAP = Alignment(wrap_text=True, vertical="top")
_TOP = Alignment(vertical="top")

RANKING_HEADERS = (
    "Rank", "Group (1 = both gates met)", "Candidate name", "File name",
    "Materials invoicing", "Materials invoicing points", "AR follow-through", "AR follow-through points",
    "Combined AR score (max 75)", "Payroll", "Payroll points", "Total (max 100)",
    "Vendor AP (0 points, not scored)", "Accounting degree gate", "Advanced Excel gate", "Both gates met",
    "Needs review", "Review reasons", "Possible duplicate of",
)
_RANKING_WIDTHS = (7, 12, 30, 34, 12, 12, 12, 12, 14, 10, 10, 12, 14, 22, 22, 11, 10, 70, 70)
_RANKING_WRAPPED = {18, 19}

NOT_ASSESSED_TITLE = "Could not be assessed (listed with the reason; never scored or ranked)"
NOT_ASSESSED_HEADERS = ("File name", "Reason", "Possible duplicate of")

EVIDENCE_HEADERS = (
    "Rank", "Candidate name", "File name", "Item", "Rating or gate status", "Points", "How the evidence was used",
    "Quote from the resume", "Section", "Page", "Employer", "Job title", "Dates as written", "Calculated tenure",
    "Missing facts", "Explanation",
)
_EVIDENCE_WIDTHS = (7, 28, 32, 28, 20, 9, 34, 70, 24, 7, 28, 28, 24, 16, 46, 70)
_EVIDENCE_WRAPPED = {8, 15, 16}

USE_SUPPORTS = "Supports the rating"
USE_SUPPORTS_GATE = "Supports the gate status"
USE_NONE = "No qualifying evidence found"
CONSIDERED_LABELS = {
    "excluded_by_tenure": "Not counted: excluded by tenure (job under 12 months)",
    "tenure_uncertain": "Not counted: job length uncertain",
    "not_tied_to_job": "Not counted: not tied to a dated job",
    "does_not_qualify": "Not counted: does not qualify",
}

RULES_HEADERS = ("Section", "Item", "Yes points", "Maybe points", "No points", "Rule, as written in the Scoring Rules")
_RULES_WIDTHS = (32, 46, 11, 13, 11, 120)

RULES_TITLE = "Scoring Rules – Excel & Cost Accountant"
RULES_INTRO = (
    "These rules apply to the Excel & Cost Accountant role at a metals distributor. They are applied by "
    "deterministic code after the AI has extracted each job's dates and duties with citations."
)
_EVALUATION_DATE_RULE = 'Use this date for any job marked "Present" or otherwise ongoing.'

_S1, _S2, _S3 = "1. Scored criteria", "2. Displayed but not scored", "3. Ratings and points"
_S4, _S5, _S6 = "4. Tenure", "5. Combining evidence across jobs", "6. Total score"
_S7, _S8, _S9 = "7. Gates", "8. Ranking order", "9. Evidence and explanations"
_NOT_MATERIALS = "Customer materials invoicing: what does not qualify"
_NOT_AR = "AR follow-through: what does not qualify"

# (section, item, criterion whose points are shown or None, rule text exactly as in the Scoring Rules)
RULE_ROWS: tuple[tuple[str, str, str | None, str], ...] = (
    (_S1, "Customer materials invoicing", "materials_invoicing",
     "The candidate personally prepared, processed or issued customer invoices for physical products, "
     "equipment, parts or materials. A mixed invoice qualifies if it explicitly includes materials."),
    (_S1, "AR follow-through", "ar_follow_through",
     "Customer-account reconciliation, cash application, or collections. One of these is enough. "
     "Service receivables qualify."),
    (_S1, "Payroll", "payroll",
     "Direct employee payroll processing or other substantive, hands-on payroll work."),
    (_S1, _NOT_MATERIALS, None, "Labor-only, rent-only and service-only billing earn 0."),
    (_S1, _NOT_MATERIALS, None,
     "Industry, employer type or job title alone does not establish materials invoicing. The resume must "
     "describe invoicing for physical products or materials."),
    (_S1, _NOT_MATERIALS, None,
     "If the resume shows customer invoicing but does not make clear whether the invoices covered materials "
     "or only labor or services, the rating is Maybe, and the missing fact must be stated (for example, "
     '"unclear whether invoices included materials or covered labor only").'),
    (_S1, _NOT_AR, None, "General ledger reconciliation or bank reconciliation alone does not count."),
    (_S1, _NOT_AR, None, "Vendor invoice work (accounts payable) does not count as AR."),
    (_S1, "Payroll: Maybe", None,
     "Adjacent duties, such as payroll tax support, or oversight without clear processing, may be rated Maybe."),
    (_S1, "Combined AR score", None,
     "Customer materials invoicing and AR follow-through are shown as two separate components and combined "
     "into an AR score of up to 75."),
    (_S2, "Vendor AP", "vendor_ap",
     "Yes / Maybe / No. Vendor invoice coding, matching, entry, review or payment approval. Displayed "
     "separately and never added to the total."),
    (_S3, "Yes", None, "Full points for the criterion"),
    (_S3, "Maybe", None, "Half points for the criterion. The missing fact must be stated."),
    (_S3, "No", None, "0"),
    (_S3, "Half points", None,
     "Half points: materials invoicing Maybe = 32.50; AR follow-through Maybe = 5.00; payroll Maybe = 12.50."),
    (_S4, "Minimum tenure", None,
     "A job must last at least 12 months for its duties to qualify. Exactly 12 months qualifies."),
    (_S4, "Each job on its own", None,
     "Evaluate each job individually. Never add together two or more short jobs to reach 12 months."),
    (_S4, "Month-only dates", None,
     "For month-only dates, tenure is the number of elapsed calendar months between the start month and the "
     "end month. For example, April 2026 – November 2026 = 7 months; January 2024 – January 2025 = 12 months."),
    (_S4, "Ongoing jobs", None,
     "Ongoing jobs run to the evaluation date, December 2026. For example, March 2021 – Present = 69 months."),
    (_S4, "Excluded by tenure", None,
     'Duties from a job shorter than 12 months are recorded as "excluded by tenure" and earn no points.'),
    (_S5, "Strongest single job", None,
     "For each criterion, use the strongest eligible rating found in any single qualifying job."),
    (_S5, "No stacking", None,
     "Extra jobs do not stack. Two qualifying jobs with materials invoicing still earn at most 65."),
    (_S6, "Total", None, "Total = AR score (materials invoicing + AR follow-through) + payroll."),
    (_S6, "Maximum and decimals", None,
     "Maximum total: 100. Show totals to two decimal places (for example, 67.50)."),
    (_S7, "What gates do", None,
     "Gates do not add or remove points. They decide which group a candidate is ranked in."),
    (_S7, "Accounting degree: Met", None,
     "A bachelor's degree with an explicit Accounting major or concentration (for example, "
     '"B.S. in Accounting" or "B.A. in Business Administration, Concentration in Accounting")'),
    (_S7, "Accounting degree: Unverified", None, "No degree information, or unclear"),
    (_S7, "Accounting degree: Documented mismatch", None,
     "A documented degree in another field (for example, Finance) with no Accounting major or concentration"),
    (_S7, "Advanced Excel: Met", None,
     "Concrete techniques, such as PivotTables together with advanced lookups (VLOOKUP, XLOOKUP, "
     "INDEX-MATCH), Power Query, or a substantiated Excel workflow"),
    (_S7, "Advanced Excel: Unverified", None,
     'Only a generic mention such as "Proficient in Microsoft Excel" or "Microsoft Excel", or no mention'),
    (_S7, "Advanced Excel: Documented mismatch", None, "The resume states the candidate does not use Excel"),
    (_S7, "Generic Excel mention", None,
     "A generic Excel mention remains unverified until adequate evidence is provided."),
    (_S7, "Unverified gate", None,
     "An unverified gate prompts human review. It is never an automatic rejection."),
    (_S8, "Step 1", None, "Candidates who meet both gates are listed first, as a group."),
    (_S8, "Step 2", None, "All other candidates follow, as a second group."),
    (_S8, "Step 3", None, "Within each group, sort by total score, highest first."),
    (_S8, "Step 4", None,
     "Candidates in the same group with the same total share a rank and are listed alphabetically by last "
     "name. The next rank skips the tied positions (for example, 1, 2, 3, 3, 5)."),
    (_S9, "Citations", None, "Every rating should point to the resume, job and section that supports it."),
    (_S9, "Reported and calculated", None, "Keep resume-reported facts separate from calculated tenure."),
    (_S9, "Unreadable files", None,
     "A file that cannot be read is listed separately and is never scored as zero."),
)


# --- cell helpers ----------------------------------------------------------------------------------


def safe_text(value: Any) -> str:
    """Text that Excel can store: control characters removed, cut to the cell limit. Words unchanged."""
    return ILLEGAL_CHARACTERS_RE.sub("", str(value))[:_MAX_CELL_CHARS]


def _put(ws: Worksheet, row: int, column: int, value: Any, *, number_format: str | None = None,
         font: Font | None = None, alignment: Alignment | None = None, fill: PatternFill | None = None) -> None:
    cell = ws.cell(row=row, column=column)
    if isinstance(value, str):
        if value:
            cell.value = safe_text(value)
            cell.data_type = "s"  # always text: "=..." from a resume must never be read as a formula
    elif value is not None:
        cell.value = value
    if number_format:
        cell.number_format = number_format
    if font:
        cell.font = font
    if fill:
        cell.fill = fill
    cell.alignment = alignment or _TOP


def _points(text: str) -> float:
    """A number cell for points sent as "67.50". Shown with two decimals by the cell format."""
    return float(Decimal(text))


def _header(ws: Worksheet, row: int, headers: tuple[str, ...]) -> None:
    for column, title in enumerate(headers, start=1):
        _put(ws, row, column, title, font=_HEADER_FONT, fill=_HEADER_FILL, alignment=_WRAP)


def _widths(ws: Worksheet, widths: tuple[int, ...]) -> None:
    for column, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(column)].width = width


def duplicates_text(matches: list[dict]) -> str:
    """The other files a file matches, with the kind and reason in words. A flag only (DUP1)."""
    return "; ".join(f"{m['file_name']} ({m['label']}: {m['reason']})" for m in matches)


def _yes_no(flag: bool) -> str:
    return "Yes" if flag else "No"


def _long_date(iso_date: str) -> str:
    year, month, day = (int(part) for part in iso_date[:10].split("-"))
    months = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
              "October", "November", "December")
    return f"{months[month - 1]} {day}, {year}"


def review_line(data: dict) -> str:
    """The same opening line batch answers use: how many were reviewed and how many could not be."""
    return (f"Reviewed {data['total_files']} resumes: {data['assessed']} assessed, "
            f"{data['not_assessed']} could not be assessed.")


# --- tabs ------------------------------------------------------------------------------------------


def _ranking_sheet(ws: Worksheet, data: dict) -> None:
    ws.title = SHEET_RANKING
    _put(ws, 1, 1, "Candidate ranking – Excel & Cost Accountant", font=_TITLE_FONT)
    _put(ws, 2, 1, review_line(data) + " Files that could not be assessed are listed below the table.")
    _put(ws, 3, 1, f"Evaluation date: {_long_date(data['evaluation_date'])}. Batch {data['batch_id']}, "
                   f"uploaded {data['created_at'][:10]}.")
    _put(ws, 4, 1, "Group 1 (both gates met) ranks above Group 2. Gates do not add or remove points. "
                   "Vendor AP is shown and never added to the total. A possible duplicate is flagged only: "
                   "it keeps its own row, score and rank. Decision support only: people decide.")
    header_row = 6
    _header(ws, header_row, RANKING_HEADERS)
    row = header_row
    for c in data["candidates"]:
        row += 1
        values: tuple[Any, ...] = (
            c["rank"], c["group"], c["name"], c["file_name"],
            c["materials_invoicing"]["rating"], _points(c["materials_invoicing"]["points"]),
            c["ar_follow_through"]["rating"], _points(c["ar_follow_through"]["points"]),
            _points(c["ar_score"]), c["payroll"]["rating"], _points(c["payroll"]["points"]),
            _points(c["total"]), c["vendor_ap"]["rating"], c["degree_gate"], c["excel_gate"],
            _yes_no(c["both_gates_met"]), _yes_no(c["needs_review"]), "; ".join(c["review_reasons"]),
            duplicates_text(c.get("duplicates", [])),
        )
        for column, value in enumerate(values, start=1):
            is_points = isinstance(value, float)
            _put(ws, row, column, value, number_format=_POINTS_FORMAT if is_points else None,
                 alignment=_WRAP if column in _RANKING_WRAPPED else None)
    last = get_column_letter(len(RANKING_HEADERS))
    ws.auto_filter.ref = f"A{header_row}:{last}{row}"
    ws.freeze_panes = ws.cell(row=header_row + 1, column=5)

    row += 2
    _put(ws, row, 1, NOT_ASSESSED_TITLE, font=_BOLD)
    row += 1
    name_column = RANKING_HEADERS.index("File name") + 1  # under the table's own File name column
    duplicate_column = len(RANKING_HEADERS)  # under the table's own duplicate column
    columns = (name_column, name_column + 1, duplicate_column)
    for column, title in zip(columns, NOT_ASSESSED_HEADERS):
        _put(ws, row, column, title, font=_BOLD)
    files = data["not_assessed_files"]
    if not files:
        _put(ws, row + 1, name_column, "None: every file in this batch was assessed.")
    for offset, f in enumerate(files, start=1):
        _put(ws, row + offset, name_column, f["file_name"])
        _put(ws, row + offset, name_column + 1, f["reason"])
        _put(ws, row + offset, duplicate_column, duplicates_text(f.get("duplicates", [])), alignment=_WRAP)
    _widths(ws, _RANKING_WIDTHS)


def _evidence_values(ref: dict | None) -> tuple[Any, ...]:
    """Quote, section, page, then what the resume says about the job, then the calculated tenure."""
    ref = ref or {}
    return (ref.get("excerpt"), ref.get("section"), ref.get("page"), ref.get("employer"), ref.get("title"),
            ref.get("dates_as_written"), ref.get("calculated_tenure"))


def evidence_rows(candidate: dict) -> list[tuple[Any, ...]]:
    """One row for each piece of evidence behind a candidate's ratings and gates, in display order."""
    lead = (candidate["rank"], candidate["name"], candidate["file_name"])
    rows: list[tuple[Any, ...]] = []
    for crit in candidate["criteria"]:
        support = crit.get("evidence")
        rows.append((*lead, crit["label"], crit["rating"], _points(crit["points"]),
                     USE_SUPPORTS if support else USE_NONE, *_evidence_values(support),
                     "; ".join(crit.get("missing_facts", [])), crit.get("explanation", "")))
        for item in crit.get("considered", []):
            use = CONSIDERED_LABELS.get(item["status"], "Not counted: " + item["status"].replace("_", " "))
            rows.append((*lead, crit["label"], None, None, use, *_evidence_values(item.get("evidence")),
                         None, item.get("reason", "")))
    for gate in candidate["gates"]:
        explanation = "; ".join([gate.get("reason", ""), *gate.get("flags", [])]).strip("; ")
        seen: list[tuple] = []
        for ref in gate.get("support", []):
            values = _evidence_values(ref)
            if values not in seen:
                seen.append(values)
        for values in seen or [_evidence_values(None)]:
            rows.append((*lead, gate["gate"] + " gate", gate["status"], None,
                         USE_SUPPORTS_GATE if seen else USE_NONE, *values, None, explanation))
    return rows


def _evidence_sheet(ws: Worksheet, data: dict) -> None:
    _put(ws, 1, 1, "Evidence behind every rating and gate", font=_TITLE_FONT)
    _put(ws, 2, 1, "One row for each quote. Quotes are the resume's own words; each cites the file, the "
                   "section and the page. Dates are shown as written, next to the tenure the code calculated.")
    header_row = 4
    _header(ws, header_row, EVIDENCE_HEADERS)
    row = header_row
    for candidate in data["candidates"]:
        for values in evidence_rows(candidate):
            row += 1
            for column, value in enumerate(values, start=1):
                _put(ws, row, column, value, number_format=_POINTS_FORMAT if column == 6 else None,
                     alignment=_WRAP if column in _EVIDENCE_WRAPPED else None)
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(EVIDENCE_HEADERS))}{row}"
    ws.freeze_panes = ws.cell(row=header_row + 1, column=4)
    _widths(ws, _EVIDENCE_WIDTHS)


def evaluation_date_line() -> str:
    return f"Evaluation date: {_long_date(rules.EVALUATION_DATE.isoformat())}. {_EVALUATION_DATE_RULE}"


def _rules_sheet(ws: Worksheet) -> None:
    _put(ws, 1, 1, RULES_TITLE, font=_TITLE_FONT)
    _put(ws, 2, 1, RULES_INTRO)
    _put(ws, 3, 1, evaluation_date_line())
    header_row = 5
    _header(ws, header_row, RULES_HEADERS)
    for row, (section, item, criterion, text) in enumerate(RULE_ROWS, start=header_row + 1):
        _put(ws, row, 1, section)
        _put(ws, row, 2, item)
        if criterion:
            for column, rating in zip((3, 4, 5), ("Yes", "Maybe", "No")):
                _put(ws, row, column, rules.POINTS[criterion][rating] / 100, number_format=_POINTS_FORMAT)
        _put(ws, row, 6, text, alignment=_WRAP)
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
    _widths(ws, _RULES_WIDTHS)


# --- workbook --------------------------------------------------------------------------------------


def build_workbook(data: dict) -> bytes:
    """The .xlsx file for one finished batch. `data` comes from services.views.export_data."""
    wb = Workbook()
    _ranking_sheet(wb.active, data)
    _evidence_sheet(wb.create_sheet(SHEET_EVIDENCE), data)
    _rules_sheet(wb.create_sheet(SHEET_RULES))
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def file_name(data: dict) -> str:
    """Built from the batch's own date and id only, never from uploaded names."""
    return f"resume-review-{data['created_at'][:10]}-{data['batch_id'][:8]}.xlsx"
