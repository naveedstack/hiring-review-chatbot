"""Duplicate detection: the same resume uploaded twice, or the same person in two files.

A duplicate is flagged for the reviewer and changes nothing else. Synthetic data only.
"""

import ast
import json
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.core import duplicates
from app.core.duplicates import EMPTY_SHA256, Entry, compare, find_duplicates, fingerprint
from app.core.names import person_key
from tests.test_api import engine, make_client, no_sleep, upload  # noqa: F401  (pytest fixtures)
from tests.test_extract_pipeline import RESUME_TEXT, pdf

EMAIL = "jane.sample@example.com"
PHONE = "(555) 010-1234"
CONTACT_LINE = f"\n{EMAIL} | {PHONE}"
# The same person's resume in two versions: same name and contact details, different text.
VERSION_A = RESUME_TEXT + CONTACT_LINE
VERSION_B = RESUME_TEXT + CONTACT_LINE + "\n\nCERTIFICATIONS\nNotary Public, 2019"
LONG_BODY = "Prepared monthly reports for the finance team and kept the ledgers in order. " * 4


def entry(file_id, name=None, text="", sha=None, file_name=None):
    return Entry(file_id, file_name or f"File {file_id}.pdf", sha or f"sha-{file_id}", fingerprint(text), name)


# --- comparison keys -------------------------------------------------------------------------------


@pytest.mark.parametrize("written", ["(555) 010-1234", "555-010-1234", "555.010.1234", "555 010 1234",
                                     "5550101234", "+1 555 010 1234", "1-555-010-1234"])
def test_phone_numbers_written_differently_give_one_key(written):
    assert fingerprint(f"Jane Sample\nPhone: {written}\n").phones == {"5550101234"}


@pytest.mark.parametrize("text", [
    "Billing Clerk 2015 - 2018, Payroll Clerk 2019 - 2021",
    "Jan 2015-2018 2019-2021",
    "Managed a budget of $1,250,000 and 12,500 invoices a year",
    "01/2019 - 12/2021",
    "Reduced close time from 10 days to 5 (2019-2020)",
])
def test_dates_and_amounts_are_not_read_as_phone_numbers(text):
    assert fingerprint(text).phones == frozenset()


def test_email_addresses_are_compared_without_case():
    assert fingerprint("Jane.Sample@Example.COM").emails == fingerprint("jane.sample@example.com").emails == {EMAIL}


def test_text_key_ignores_spacing_and_case_and_needs_enough_text():
    assert fingerprint(LONG_BODY).text_key == fingerprint(LONG_BODY.upper().replace(" ", "   ")).text_key
    assert fingerprint(LONG_BODY).text_key != fingerprint(LONG_BODY + "One more line.").text_key
    assert fingerprint("Too short to compare").text_key is None
    assert fingerprint("") == fingerprint(None) == duplicates.Fingerprint()


@pytest.mark.parametrize("a, b", [
    ("Jane Q. Sample", "Jane Sample"), ("Jane Sample", "SAMPLE, Jane"), ("Jane Sample, CPA", "jane sample"),
    ("José Ramírez", "Jose Ramirez"), ('Jane "JJ" Sample', "Jane Sample"), ("Jane (Janie) Sample", "Jane Sample"),
])
def test_the_same_name_written_differently_gives_one_key(a, b):
    assert person_key(a) == person_key(b) is not None


def test_different_names_and_one_word_names_do_not_match():
    assert person_key("Jane Sample") != person_key("John Sample")
    assert person_key("Sample") is None and person_key("J. Sample") is None


# --- how two files match ---------------------------------------------------------------------------


def test_identical_bytes_are_the_same_file():
    a, b = entry(1, sha="abc"), entry(2, sha="abc")
    assert compare(a, b) == ("same_file", duplicates.REASON_SAME_FILE)


def test_empty_or_unread_uploads_are_never_called_the_same_file():
    # An empty upload and one over the size limit are both stored with the hash of no bytes.
    assert compare(entry(1, sha=EMPTY_SHA256), entry(2, sha=EMPTY_SHA256)) is None


def test_same_text_in_a_different_file_is_the_same_resume():
    a, b = entry(1, text=LONG_BODY), entry(2, text="  " + LONG_BODY.replace(". ", ".\n"))
    assert compare(a, b) == ("same_text", duplicates.REASON_SAME_TEXT)


def test_same_name_with_a_shared_email_or_phone_is_the_same_person():
    a = entry(1, "Jane Q. Sample", f"Version one. {EMAIL} {PHONE}")
    assert compare(a, entry(2, "Jane Sample", f"Version two. {EMAIL}")) == ("same_person", "same name and email address")
    assert compare(a, entry(3, "SAMPLE, Jane", "Version three. 555.010.1234")) == ("same_person", "same name and phone number")
    assert compare(a, entry(4, "Jane Sample", f"Version four. {EMAIL} 555-010-1234")) == (
        "same_person", "same name and email address and phone number")


def test_same_name_alone_is_only_a_possible_duplicate():
    a = entry(1, "Jane Sample", "jane.one@example.com")
    b = entry(2, "Jane Sample", "jane.two@example.com")
    assert compare(a, b) == ("possible", "same name, but no shared email address or phone number")


def test_shared_contact_details_with_another_name_is_only_a_possible_duplicate():
    a = entry(1, "Jane Sample", f"Reference: {EMAIL}")
    b = entry(2, "John Example", f"Reference: {EMAIL}")
    assert compare(a, b) == ("possible", "same email address, but a different name")
    # A name that was not found in the resume cannot be compared; the file name is never used as a name.
    c = entry(3, None, f"Contact {EMAIL}")
    assert compare(a, c) == ("possible", "same email address; the names could not be compared")


def test_files_with_nothing_in_common_do_not_match():
    a = entry(1, "Jane Sample", "jane@example.com 555-010-1234")
    b = entry(2, "John Example", "john@example.com 555-010-9999")
    assert compare(a, b) is None and find_duplicates([a, b]) == {}


def test_every_match_is_listed_on_both_files_strongest_kind_first():
    one = entry(1, "Jane Sample", f"A {EMAIL}", sha="same", file_name="Jane.pdf")
    copy = entry(2, "Jane Sample", f"A {EMAIL}", sha="same", file_name="Jane (1).pdf")
    version = entry(3, "Jane Sample", f"B {EMAIL}", file_name="Jane v2.pdf")
    other = entry(4, "John Example", "john@example.com", file_name="John.pdf")
    found = find_duplicates([one, copy, version, other])
    assert set(found) == {1, 2, 3}
    assert [(m.other_id, m.kind, m.label) for m in found[1]] == [(2, "same_file", "Same file"),
                                                                 (3, "same_person", "Same person")]
    assert [(m.other_id, m.kind) for m in found[3]] == [(2, "same_person"), (1, "same_person")]


# --- through the API: flagged, and nothing else changes ----------------------------------------------


@pytest.fixture
def batch(engine):
    """Jane's resume twice as the same file, a second version of it, an unrelated resume, and the
    same broken file twice."""
    tc, app, fake = make_client(engine)
    from tests.test_api import PAYROLL_ONLY_TEXT

    same_bytes = pdf(VERSION_A)
    files = [("Jane Sample.pdf", same_bytes), ("Jane Sample (1).pdf", same_bytes),
             ("Jane Sample v2.pdf", pdf(VERSION_B)), ("John Example.pdf", pdf(PAYROLL_ONLY_TEXT)),
             ("Scan.pdf", b"this is not a pdf"), ("Scan copy.pdf", b"this is not a pdf")]
    with tc:
        yield tc, upload(tc, app, files), fake


def by_file(rows):
    return {r["file_name"]: r for r in rows}


def test_ranking_flags_the_same_file_and_the_same_person(batch):
    tc, batch_id, _ = batch
    rk = tc.get(f"/api/batches/{batch_id}/ranking").json()
    rows = by_file(rk["rows"])
    assert rk["duplicate_files"] == 5  # three Jane files and the two copies of the broken file

    first = rows["Jane Sample.pdf"]["duplicates"]
    assert [(d["file_name"], d["kind"], d["label"], d["reason"]) for d in first] == [
        ("Jane Sample (1).pdf", "same_file", "Same file", duplicates.REASON_SAME_FILE),
        ("Jane Sample v2.pdf", "same_person", "Same person", "same name and email address and phone number"),
    ]
    assert {d["candidate_id"] for d in first} == {rows["Jane Sample (1).pdf"]["candidate_id"],
                                                 rows["Jane Sample v2.pdf"]["candidate_id"]}
    assert [d["kind"] for d in rows["Jane Sample v2.pdf"]["duplicates"]] == ["same_person", "same_person"]
    assert rows["John Example.pdf"]["duplicates"] == []


def test_a_duplicate_keeps_its_own_row_score_and_rank(batch):
    tc, batch_id, _ = batch
    rk = tc.get(f"/api/batches/{batch_id}/ranking").json()
    rows = by_file(rk["rows"])
    assert (rk["assessed"], rk["not_assessed"], len(rk["rows"])) == (4, 2, 4)  # no row was merged or removed
    # All three Jane files score exactly what a single upload of that resume scores, and tie at rank 1.
    for name in ("Jane Sample.pdf", "Jane Sample (1).pdf", "Jane Sample v2.pdf"):
        assert (rows[name]["total"], rows[name]["rank"], rows[name]["group"]) == ("100.00", 1, 1)
        assert "duplicate" not in " ".join(rows[name]["review_reasons"]).lower()
    # The next candidate's rank counts every row above it, as the Scoring Rules say (1, 1, 1, 4).
    assert rows["John Example.pdf"]["rank"] == 4 and rows["John Example.pdf"]["total"] == "25.00"


def test_unreadable_copies_are_flagged_and_still_never_scored(batch):
    tc, batch_id, _ = batch
    un = by_file(tc.get(f"/api/batches/{batch_id}/unreadable").json()["files"])
    assert [(d["file_name"], d["kind"]) for d in un["Scan.pdf"]["duplicates"]] == [("Scan copy.pdf", "same_file")]
    assert "total" not in un["Scan.pdf"] and "rank" not in un["Scan.pdf"]
    status = by_file(tc.get(f"/api/batches/{batch_id}/status").json()["files"])
    assert [d["file_name"] for d in status["Scan copy.pdf"]["duplicates"]] == ["Scan.pdf"]
    assert status["Scan copy.pdf"]["total"] is None
    assert [d["kind"] for d in status["Jane Sample (1).pdf"]["duplicates"]] == ["same_file", "same_person"]


def test_candidate_page_lists_the_other_files(batch):
    tc, batch_id, _ = batch
    rows = by_file(tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"])
    detail = tc.get(f"/api/batches/{batch_id}/candidates/{rows['Jane Sample v2.pdf']['candidate_id']}").json()
    assert {d["file_name"] for d in detail["duplicates"]} == {"Jane Sample.pdf", "Jane Sample (1).pdf"}
    assert detail["total"] == "100.00" and detail["rank"] == 1
    scan = by_file(tc.get(f"/api/batches/{batch_id}/unreadable").json()["files"])["Scan.pdf"]
    not_assessed = tc.get(f"/api/batches/{batch_id}/candidates/{scan['candidate_id']}").json()
    assert not_assessed["assessed"] is False and [d["file_name"] for d in not_assessed["duplicates"]] == ["Scan copy.pdf"]


def test_contact_details_are_compared_but_never_sent_out(batch):
    tc, batch_id, _ = batch
    rows = tc.get(f"/api/batches/{batch_id}/ranking").json()
    status = tc.get(f"/api/batches/{batch_id}/status").json()
    for body in (rows, status):
        for item in body.get("rows", body.get("files")):
            text = json.dumps(item["duplicates"])
            assert EMAIL not in text and "010-1234" not in text and "5550101234" not in text


def test_detection_makes_no_ai_call(batch):
    tc, batch_id, fake = batch
    before = len(fake.calls)
    tc.get(f"/api/batches/{batch_id}/ranking")
    tc.get(f"/api/batches/{batch_id}/status")
    assert len(fake.calls) == before


def test_export_names_the_possible_duplicates(batch):
    tc, batch_id, _ = batch
    ws = load_workbook(BytesIO(tc.get(f"/api/batches/{batch_id}/export.xlsx").content))["Ranking"]
    headers = [c.value for c in ws[6]]
    column = headers.index("Possible duplicate of") + 1
    cells = {ws.cell(row=r, column=headers.index("File name") + 1).value: ws.cell(row=r, column=column).value
             for r in range(7, 11)}
    assert cells["Jane Sample.pdf"] == (
        "Jane Sample (1).pdf (Same file: identical file (the same bytes uploaded twice)); "
        "Jane Sample v2.pdf (Same person: same name and email address and phone number)")
    assert cells["John Example.pdf"] is None
    # The two broken copies are listed below the table, each naming the other, with no score.
    listed = {row[3].value: row[column - 1].value for row in ws.iter_rows(min_row=12) if row[3].value}
    assert listed["Scan.pdf"].startswith("Scan copy.pdf (Same file")


def test_the_same_resume_saved_as_two_different_files_is_flagged_by_its_text(engine):
    first, second = pdf(VERSION_A), pdf(VERSION_A)  # written twice: same words, different bytes
    assert first != second
    tc, app, _ = make_client(engine)
    with tc:
        batch_id = upload(tc, app, [("Resume.pdf", first), ("Resume final.pdf", second)])
        rows = by_file(tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"])
    assert [(d["file_name"], d["kind"], d["label"]) for d in rows["Resume.pdf"]["duplicates"]] == [
        ("Resume final.pdf", "same_text", "Same resume text")]


def test_oversized_files_are_not_called_duplicates_of_each_other(engine):
    tc, _, _ = make_client(engine, max_upload_mb=0)
    with tc:
        r = tc.post("/api/batches", files=[("files", ("Big one.pdf", pdf(), "application/pdf")),
                                           ("files", ("Big two.pdf", pdf(VERSION_B), "application/pdf"))])
        un = tc.get(f"/api/batches/{r.json()['batch_id']}/unreadable").json()
        assert [f["duplicates"] for f in un["files"]] == [[], []]


# --- separation ------------------------------------------------------------------------------------


def test_duplicates_module_is_pure_and_scoring_never_imports_it():
    core = Path(duplicates.__file__).parent

    def imports(path):
        tree = ast.parse(path.read_text())
        found = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        return found | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}

    assert {m for m in imports(core / "duplicates.py") if m.startswith("app.")} == {"app.core.names", "app.core.normalize"}
    for module in ("scoring.py", "ranking.py", "dates.py", "rules.py"):
        assert not {m for m in imports(core / module) if "duplicates" in m}
