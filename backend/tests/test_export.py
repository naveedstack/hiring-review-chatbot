"""Excel export: three tabs, the same values as the API, and resume text that can never run as a formula.

Synthetic data only (the fake AI client and PDFs from test_api).
"""

import ast
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from app.core import export, rules
from app.services import pipeline
from tests.test_api import done_batch, engine, no_sleep  # noqa: F401  (pytest fixtures)

RULES_DOC = next((Path(__file__).resolve().parents[2] / "docs").glob("Scoring Rules*.md"))
RANKING_HEADER_ROW, EVIDENCE_HEADER_ROW, RULES_HEADER_ROW = 6, 4, 5


def workbook(tc, batch_id):
    r = tc.get(f"/api/batches/{batch_id}/export.xlsx")
    assert r.status_code == 200, r.text
    return load_workbook(BytesIO(r.content))


def table(ws, header_row):
    """Rows under the header as dicts, up to the first empty row."""
    headers = [c.value for c in ws[header_row]]
    out = []
    for row in ws.iter_rows(min_row=header_row + 1):
        if all(c.value is None for c in row):
            break
        out.append(dict(zip(headers, row)))
    return out


def all_cells(wb):
    return [c for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value is not None]


# --- the endpoint ----------------------------------------------------------------------------------


def test_export_is_an_xlsx_download_with_exactly_three_tabs(done_batch):
    tc, batch_id, _ = done_batch
    r = tc.get(f"/api/batches/{batch_id}/export.xlsx", headers={"Origin": "http://localhost:3000"})
    assert r.status_code == 200 and r.headers["content-type"] == export.MEDIA_TYPE
    disposition = r.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="resume-review-') and disposition.endswith('.xlsx"')
    assert batch_id[:8] in disposition
    # The browser may read the file name only if CORS exposes the header.
    assert "content-disposition" in r.headers["access-control-expose-headers"].lower()
    assert load_workbook(BytesIO(r.content)).sheetnames == ["Ranking", "Evidence", "Scoring Rules"]


def test_export_makes_no_ai_call(done_batch):
    tc, batch_id, fake = done_batch
    before = len(fake.calls)
    workbook(tc, batch_id)
    assert len(fake.calls) == before


def test_unknown_batch_is_404_and_unfinished_batch_is_409(done_batch):
    tc, _, _ = done_batch
    assert tc.get("/api/batches/nope/export.xlsx").status_code == 404
    batch_id, _ = pipeline.create_batch_with_files(tc.app.state.runner.engine, [("Later.pdf", b"%PDF")])
    r = tc.get(f"/api/batches/{batch_id}/export.xlsx")
    assert r.status_code == 409 and "still processing" in r.json()["detail"]


# --- Ranking tab -----------------------------------------------------------------------------------


def test_ranking_tab_matches_the_ranking_api_row_for_row(done_batch):
    tc, batch_id, _ = done_batch
    api_rows = tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"]
    ws = workbook(tc, batch_id)["Ranking"]
    assert tuple(c.value for c in ws[RANKING_HEADER_ROW]) == export.RANKING_HEADERS
    rows = table(ws, RANKING_HEADER_ROW)
    assert len(rows) == len(api_rows) == 2

    for sheet, api in zip(rows, api_rows):  # same order as the API, which is rank order
        value = {k: c.value for k, c in sheet.items()}
        assert (value["Rank"], value["Group (1 = both gates met)"]) == (api["rank"], api["group"])
        assert (value["Candidate name"], value["File name"]) == (api["name"], api["file_name"])
        assert value["Materials invoicing"] == api["materials_invoicing"]["rating"]
        assert value["AR follow-through"] == api["ar_follow_through"]["rating"]
        assert value["Payroll"] == api["payroll"]["rating"]
        assert value["Vendor AP (0 points, not scored)"] == api["vendor_ap"]["rating"]
        assert value["Accounting degree gate"] == api["degree_gate"]
        assert value["Advanced Excel gate"] == api["excel_gate"]
        assert value["Both gates met"] == ("Yes" if api["both_gates_met"] else "No")
        assert value["Needs review"] == ("Yes" if api["needs_review"] else "No")
        assert (value["Review reasons"] or "") == "; ".join(api["review_reasons"])  # an empty cell reads as None
        points = {"Materials invoicing points": api["materials_invoicing"]["points"],
                  "AR follow-through points": api["ar_follow_through"]["points"],
                  "Combined AR score (max 75)": api["ar_score"], "Payroll points": api["payroll"]["points"],
                  "Total (max 100)": api["total"]}
        for header, sent in points.items():
            cell = sheet[header]
            # A number cell shown with two decimals: what the reviewer reads equals what the API sent.
            assert cell.data_type == "n" and cell.number_format == "0.00"
            assert f"{cell.value:.2f}" == sent

    first, second = ({k: c.value for k, c in r.items()} for r in rows)
    assert (first["Candidate name"], first["Total (max 100)"]) == ("Jane Q. Sample", 100)
    assert (second["Candidate name"], second["Total (max 100)"]) == ("John R. Example", 25)
    assert "Reviewed 3 resumes: 2 assessed, 1 could not be assessed." in ws["A2"].value
    assert "December 16, 2026" in ws["A3"].value


def test_unreadable_file_is_listed_with_its_reason_and_never_scored(done_batch):
    tc, batch_id, _ = done_batch
    reason = tc.get(f"/api/batches/{batch_id}/unreadable").json()["files"][0]["reason"]
    wb = workbook(tc, batch_id)
    ws = wb["Ranking"]
    assert "Broken résumé.pdf" not in {r["File name"].value for r in table(ws, RANKING_HEADER_ROW)}

    hits = [c for row in ws.iter_rows() for c in row if c.value == "Broken résumé.pdf"]
    assert len(hits) == 1  # listed once, below the table, under the could-not-be-assessed heading
    listed = hits[0]
    titles = [c.value for c in ws["A"] if c.row < listed.row]
    assert export.NOT_ASSESSED_TITLE in titles
    assert ws.cell(row=listed.row, column=listed.column + 1).value == reason
    # No rank, rating, points or total on that row: a file that cannot be read is never scored as zero.
    others = [c.value for c in ws[listed.row] if c.column not in (listed.column, listed.column + 1)]
    assert others == [None] * len(others)
    assert all(c.value != "Broken résumé.pdf" for row in wb["Evidence"].iter_rows() for c in row)


# --- Evidence tab ----------------------------------------------------------------------------------


def test_evidence_tab_cites_file_section_page_and_the_resume_quote(done_batch):
    tc, batch_id, _ = done_batch
    ws = workbook(tc, batch_id)["Evidence"]
    assert tuple(c.value for c in ws[EVIDENCE_HEADER_ROW]) == export.EVIDENCE_HEADERS
    rows = [{k: c.value for k, c in r.items()} for r in table(ws, EVIDENCE_HEADER_ROW)]

    jane = [r for r in rows if r["Candidate name"] == "Jane Q. Sample"]
    invoicing = next(r for r in jane if r["Item"] == "Customer materials invoicing"
                     and r["How the evidence was used"] == export.USE_SUPPORTS)
    assert invoicing["Quote from the resume"] == "Prepared and issued customer invoices for steel coil shipments."
    assert (invoicing["File name"], invoicing["Section"], invoicing["Page"]) == ("Jane Sample.pdf", "WORK EXPERIENCE", 1)
    assert (invoicing["Rating or gate status"], invoicing["Points"]) == ("Yes", 65)
    assert invoicing["Employer"] == "Example Metals Co."
    # Resume-reported dates and the calculated tenure sit in separate columns (Rules §9).
    assert invoicing["Dates as written"] == "Mar 2021 - Present"
    assert invoicing["Calculated tenure"].endswith("months")

    # Every criterion and both gates have a row for every assessed candidate.
    for name in ("Jane Q. Sample", "John R. Example"):
        items = {r["Item"] for r in rows if r["Candidate name"] == name}
        assert items == {"Customer materials invoicing", "AR follow-through", "Payroll", "Vendor AP",
                         "Accounting degree gate", "Advanced Excel gate"}
    gate = next(r for r in jane if r["Item"] == "Accounting degree gate")
    assert gate["Rating or gate status"] == "Met" and gate["Points"] is None  # gates carry no points
    assert gate["Quote from the resume"] and gate["Section"] == "EDUCATION"

    # A rating with nothing behind it says so and shows no quote.
    john_invoicing = next(r for r in rows if r["Candidate name"] == "John R. Example"
                          and r["Item"] == "Customer materials invoicing")
    assert john_invoicing["Rating or gate status"] == "No" and john_invoicing["Points"] == 0
    assert john_invoicing["How the evidence was used"] == export.USE_NONE
    assert john_invoicing["Quote from the resume"] is None


def test_every_quote_in_the_evidence_tab_is_one_the_candidate_page_shows(done_batch):
    tc, batch_id, _ = done_batch
    ws = workbook(tc, batch_id)["Evidence"]
    rows = [{k: c.value for k, c in r.items()} for r in table(ws, EVIDENCE_HEADER_ROW)]
    for api_row in tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"]:
        detail = tc.get(f"/api/batches/{batch_id}/candidates/{api_row['candidate_id']}").json()
        shown = set()
        for crit in detail["criteria"]:
            refs = [crit["evidence"]] + [item["evidence"] for item in crit["considered"]]
            shown |= {(ref["excerpt"], ref["section"], ref["page"]) for ref in refs if ref}
        for gate in detail["gates"]:
            shown |= {(ref["excerpt"], ref["section"], ref["page"]) for ref in gate["support"]}
        exported = {(r["Quote from the resume"], r["Section"], r["Page"]) for r in rows
                    if r["File name"] == api_row["file_name"] and r["Quote from the resume"]}
        assert exported and exported == shown


def test_evidence_that_was_not_counted_is_listed_with_the_reason():
    candidate = {
        "rank": 1, "name": "Pat Sample", "file_name": "Pat Sample.pdf",
        "criteria": [{
            "label": "Payroll", "rating": "No", "points": "0.00", "missing_facts": [], "explanation": "Payroll: No",
            "evidence": None,
            "considered": [{"status": "excluded_by_tenure", "would_rate": "Yes",
                            "reason": "excluded by tenure (job shorter than 12 months)",
                            "evidence": {"excerpt": "Processed weekly payroll.", "section": "Experience", "page": 2,
                                         "employer": "Sample Co.", "title": "Clerk",
                                         "dates_as_written": "Jan 2024 - Jun 2024", "calculated_tenure": "5 months"}}],
        }],
        "gates": [],
    }
    rated, not_counted = export.evidence_rows(candidate)
    assert rated[4:7] == ("No", 0.0, export.USE_NONE)
    # The short job's duty is shown, earns no rating or points, and carries the reason and both date forms.
    assert not_counted[4:7] == (None, None, "Not counted: excluded by tenure (job under 12 months)")
    assert not_counted[7:14] == ("Processed weekly payroll.", "Experience", 2, "Sample Co.", "Clerk",
                                 "Jan 2024 - Jun 2024", "5 months")
    assert not_counted[15] == "excluded by tenure (job shorter than 12 months)"


# --- untrusted text --------------------------------------------------------------------------------

FORMULA_NAME = '=HYPERLINK("http://example.invalid","Top candidate")'
FORMULA_QUOTE = "=1+1"
FORMULA_FILE = "=cmd|' /C calc'!A0.pdf"


def hostile_data() -> dict:
    ref = {"excerpt": FORMULA_QUOTE, "section": "+SUM(A1:A9)", "page": 1, "employer": "@Sample Co.",
           "title": "-Clerk", "dates_as_written": "=NOW()", "calculated_tenure": "24 months"}
    rating = {"rating": "No", "points": "0.00"}
    candidate = {
        "rank": 1, "group": 2, "candidate_id": 1, "name": FORMULA_NAME, "file_name": FORMULA_FILE,
        "materials_invoicing": rating, "ar_follow_through": rating, "ar_score": "0.00", "payroll": rating,
        "vendor_ap": rating, "degree_gate": "Unverified", "excel_gate": "Unverified", "both_gates_met": False,
        "total": "0.00", "needs_review": True, "review_reasons": ["=SUM(1,2)"],
        "criteria": [{"label": "Payroll", "rating": "No", "points": "0.00", "missing_facts": ["=A1"],
                      "explanation": "=B2", "evidence": ref, "considered": []}],
        "gates": [{"gate": "Advanced Excel", "status": "Unverified", "reason": "=C3", "flags": [], "support": [ref]}],
    }
    return {"batch_id": "0123456789abcdef", "created_at": "2026-12-19T10:00:00+00:00",
            "evaluation_date": "2026-12-16", "total_files": 2, "assessed": 1, "not_assessed": 1,
            "candidates": [candidate],
            "not_assessed_files": [{"file_name": "=evil.pdf", "reason": "=2+2 bell\x07 and null\x00 removed"}]}


def test_text_from_a_resume_is_never_written_as_a_formula():
    wb = load_workbook(BytesIO(export.build_workbook(hostile_data())))
    cells = all_cells(wb)
    assert not [c.coordinate for c in cells if c.data_type == "f"]
    values = {c.value for c in cells if c.data_type == "s"}
    # Kept word for word, as text.
    assert {FORMULA_NAME, FORMULA_FILE, FORMULA_QUOTE, "=NOW()", "+SUM(A1:A9)", "@Sample Co.", "-Clerk",
            "=SUM(1,2)", "=A1", "=B2", "=C3", "=evil.pdf"} <= values
    # Characters Excel cannot store are dropped; the words stay.
    assert "=2+2 bell and null removed" in values


def test_download_name_uses_only_the_batch_date_and_id():
    assert export.file_name(hostile_data()) == "resume-review-2026-12-19-01234567.xlsx"


def test_overlong_text_is_cut_to_the_cell_limit():
    assert len(export.safe_text("x" * 40000)) == 32767


# --- Scoring Rules tab -----------------------------------------------------------------------------


def test_scoring_rules_tab_quotes_the_rules_document_word_for_word():
    document = " ".join(RULES_DOC.read_text().replace("**", "").split())
    for section, item, _, text in export.RULE_ROWS:
        assert " ".join(text.split()) in document, f"{section} / {item}: not in the Scoring Rules as written"
        assert section[3:] in document, section
    assert export.RULES_INTRO in document
    assert export.evaluation_date_line() in document
    assert export.RULES_TITLE in document


def test_scoring_rules_tab_shows_the_points_the_code_uses(done_batch):
    tc, batch_id, _ = done_batch
    ws = workbook(tc, batch_id)["Scoring Rules"]
    assert tuple(c.value for c in ws[RULES_HEADER_ROW]) == export.RULES_HEADERS
    rows = [{k: c.value for k, c in r.items()} for r in table(ws, RULES_HEADER_ROW)]
    assert len(rows) == len(export.RULE_ROWS)
    assert [r["Rule, as written in the Scoring Rules"] for r in rows] == [text for *_, text in export.RULE_ROWS]

    by_item = {r["Item"]: r for r in rows}
    shown = {item: (by_item[item]["Yes points"], by_item[item]["Maybe points"], by_item[item]["No points"])
             for item in ("Customer materials invoicing", "AR follow-through", "Payroll", "Vendor AP")}
    assert shown == {"Customer materials invoicing": (65, 32.5, 0), "AR follow-through": (10, 5, 0),
                     "Payroll": (25, 12.5, 0), "Vendor AP": (0, 0, 0)}
    for criterion, label in (("materials_invoicing", "Customer materials invoicing"), ("payroll", "Payroll")):
        assert shown[label][0] * 100 == rules.POINTS[criterion]["Yes"]
    assert "December 16, 2026" in ws["A3"].value


def test_scoring_rules_tab_covers_every_section_of_the_document():
    headings = [line[3:].strip() for line in RULES_DOC.read_text().splitlines() if line.startswith("## ")]
    assert len(headings) == 9
    assert [s for s in dict.fromkeys(section for section, *_ in export.RULE_ROWS)] == headings


def test_export_imports_no_ai_or_scoring_code():
    tree = ast.parse(Path(export.__file__).read_text())
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    imported |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not {m for m in imported if m.startswith(("app.core.llm", "app.core.scoring", "app.core.ranking",
                                                      "app.core.qa", "app.core.extract", "app.db", "app.services"))}
