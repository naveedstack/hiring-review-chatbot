"""HTTP API end to end: FastAPI TestClient + fake AI client + synthetic PDFs (no network)."""

import ast
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core import llm
from app.db import repo
from app.db.engine import init_db, make_engine, session_scope
from app.main import create_app
from app.services import pipeline
from app.services.runner import REASON_INTERRUPTED
from tests.test_extract_pipeline import HIDDEN, RESUME_TEXT, FakeClient, good_output, pdf

TWO_DP = re.compile(r"^\d+\.\d{2}$")

PAYROLL_ONLY_TEXT = (
    "John R. Example\n\nWORK EXPERIENCE\nPayroll Clerk, Sample Foods Inc.   Jan 2020 - Dec 2023\n"
    "Processed biweekly payroll for 120 employees.\n"
    "Reconciled payroll registers to the general ledger each pay period.\n"
    "Answered employee questions about deductions and direct deposit.\n\n"
    "SKILLS\nExcel PivotTables, VLOOKUP\n\nEDUCATION\nB.A. in History, State College, 2015"
)


def payroll_only_output() -> dict:
    return {
        "candidate_name": "John R. Example", "family_name": "Example",
        "jobs": [{
            "employer": "Sample Foods Inc.", "title": "Payroll Clerk", "start_text": "Jan 2020",
            "end_text": "Dec 2023", "date_excerpt": "Jan 2020 - Dec 2023",
            "duties": [{"category": "payroll_processing", "invoice_subject": None, "account_side": None,
                        "involvement": "personal", "source_section_type": "job_duty",
                        "excerpt": "Processed biweekly payroll for 120 employees."}]}],
        "other_duties": [],
        "education": [{"degree_text": "B.A. in History", "level": "bachelor", "major_text": "History",
                       "concentration_text": None, "minor_text": None, "status": "completed",
                       "date_text": "2015", "excerpt": "B.A. in History, State College, 2015"}],
        "excel_evidence": [{"technique": "pivot_tables", "excerpt": "Excel PivotTables, VLOOKUP"},
                           {"technique": "vlookup", "excerpt": "Excel PivotTables, VLOOKUP"}],
        "embedded_instructions": [],
    }


class RoutingClient(FakeClient):
    """Answers according to which synthetic resume it is shown."""

    def __init__(self):
        super().__init__([None])

    def _call(self, system, user, schema):
        self.calls.append(user)
        import json
        return json.dumps(payroll_only_output() if "John R. Example" in user else good_output())


def settings(**over) -> Settings:
    base = dict(llm_provider="fake", llm_model="", gemini_api_key="", openai_api_key="",
                database_url="sqlite://", max_concurrency=2, cors_origins=("http://localhost:3000",),
                prompt_version="v1", max_upload_mb=10, max_files=500)
    base.update(over)
    return Settings(**base)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


@pytest.fixture
def engine(tmp_path):
    # A real file, as in production: the API thread and worker threads use separate connections.
    e = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    init_db(e)
    return e


def make_client(engine, client=None, **over):
    fake = client or RoutingClient()
    app = create_app(settings(**over), engine=engine, client_factory=lambda: fake)
    return TestClient(app), app, fake


def upload(tc, app, files):
    r = tc.post("/api/batches", files=[("files", (name, data, "application/pdf")) for name, data in files])
    assert r.status_code == 202, r.text
    batch_id = r.json()["batch_id"]
    app.state.runner.wait(batch_id, timeout=30)
    return batch_id


THREE_FILES = [("Jane Sample.pdf", pdf()), ("John Example.pdf", pdf(PAYROLL_ONLY_TEXT)),
               ("Broken résumé.pdf", b"this is not a pdf")]


@pytest.fixture
def done_batch(engine):
    tc, app, fake = make_client(engine)
    with tc:
        batch_id = upload(tc, app, THREE_FILES)
        yield tc, batch_id, fake


def test_health(engine):
    tc, _, _ = make_client(engine)
    with tc:
        assert tc.get("/api/health").json()["status"] == "ok"


def test_upload_returns_batch_and_status_reaches_done(done_batch):
    tc, batch_id, _ = done_batch
    st = tc.get(f"/api/batches/{batch_id}/status").json()
    assert st["complete"] and st["status"] == "done"
    assert (st["total_files"], st["assessed"], st["not_assessed"]) == (3, 2, 1)
    names = {f["file_name"] for f in st["files"]}
    assert names == {"Jane Sample.pdf", "John Example.pdf", "Broken résumé.pdf"}  # exactly as uploaded
    assert any(b["batch_id"] == batch_id for b in tc.get("/api/batches").json())


def test_ranking_has_assessed_rows_only_in_order_with_two_decimal_totals(done_batch):
    tc, batch_id, _ = done_batch
    rk = tc.get(f"/api/batches/{batch_id}/ranking").json()
    rows = rk["rows"]
    assert len(rows) == 2 and (rk["assessed"], rk["not_assessed"]) == (2, 1)
    assert "Broken résumé.pdf" not in {r["file_name"] for r in rows}
    first, second = rows
    # Jane: both gates met (Group 1). John: History degree → mismatch (Group 2) despite payroll points.
    assert (first["name"], first["group"], first["rank"]) == ("Jane Q. Sample", 1, 1)
    assert (second["name"], second["group"], second["rank"]) == ("John R. Example", 2, 2)
    assert first["materials_invoicing"] == {"rating": "Yes", "points": "65.00"}
    assert first["ar_follow_through"]["rating"] == "Yes" and first["ar_score"] == "75.00"
    assert first["payroll"] == {"rating": "Yes", "points": "25.00"} and first["total"] == "100.00"
    assert second["total"] == "25.00" and second["degree_gate"] == "Documented mismatch"
    for r in rows:
        assert r["vendor_ap"]["points"] == "0.00"
        for v in (r["total"], r["ar_score"], r["materials_invoicing"]["points"], r["payroll"]["points"]):
            assert TWO_DP.match(v)
        assert {"degree_gate", "excel_gate", "needs_review", "review_reasons", "candidate_id"} <= r.keys()


def test_unreadable_lists_reason_and_never_a_score(done_batch):
    tc, batch_id, _ = done_batch
    un = tc.get(f"/api/batches/{batch_id}/unreadable").json()
    assert len(un["files"]) == 1
    bad = un["files"][0]
    assert bad["file_name"] == "Broken résumé.pdf" and bad["reason"]
    assert "total" not in bad and "rank" not in bad
    detail = tc.get(f"/api/batches/{batch_id}/candidates/{bad['candidate_id']}").json()
    assert detail["assessed"] is False and detail["reason"] == bad["reason"]
    assert "total" not in detail and "criteria" not in detail


def test_candidate_detail_has_citations_dates_and_tenure(done_batch):
    tc, batch_id, _ = done_batch
    row = tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"][0]
    d = tc.get(f"/api/batches/{batch_id}/candidates/{row['candidate_id']}").json()
    assert d["assessed"] and d["name"] == "Jane Q. Sample" and d["file_name"] == "Jane Sample.pdf"
    assert d["rank"] == 1 and d["total"] == "100.00"
    inv = next(c for c in d["criteria"] if c["criterion"] == "materials_invoicing")
    ev = inv["evidence"]
    assert ev["excerpt"] == "Prepared and issued customer invoices for steel coil shipments."
    assert ev["section"] == "WORK EXPERIENCE" and ev["page"] == 1
    assert ev["employer"] == "Example Metals Co." and ev["dates_as_written"] == "Mar 2021 - Present"
    assert inv["points"] == "65.00"
    job = d["jobs"][0]
    assert job["dates_as_written"] == "Mar 2021 - Present"  # as written, next to calculated months
    assert job["calculated_tenure"].endswith("months") and job["tenure_status"] == "qualifies"
    gates = {g["gate"]: g for g in d["gates"]}
    assert all(g["status"] == "Met" for g in gates.values())
    assert any(s["excerpt"] for g in gates.values() for s in g["support"])
    assert d["unusual_text"] == [] and d["needs_review"] is False


def test_unknown_batch_or_candidate_from_another_batch_is_404(done_batch):
    tc, batch_id, _ = done_batch
    assert tc.get("/api/batches/nope/ranking").status_code == 404
    assert tc.get("/api/batches/nope/status").status_code == 404
    assert tc.get(f"/api/batches/{batch_id}/candidates/99999").status_code == 404
    other = upload(tc, tc.app, [("Jane again.pdf", pdf())])
    other_id = tc.get(f"/api/batches/{other}/status").json()["files"][0]["candidate_id"]
    assert tc.get(f"/api/batches/{batch_id}/candidates/{other_id}").status_code == 404


def test_cached_extraction_is_reused_across_batches(done_batch):
    tc, _, fake = done_batch
    calls = len(fake.calls)
    upload(tc, tc.app, [("Jane Sample copy.pdf", THREE_FILES[0][1])])  # same bytes, same hash
    assert len(fake.calls) == calls


def test_hidden_text_sets_needs_review_with_reason(engine):
    tc, app, _ = make_client(engine)
    with tc:
        batch_id = upload(tc, app, [("Hidden.pdf", pdf(hidden=HIDDEN))])
        row = tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"][0]
        assert row["needs_review"] and pipeline.REVIEW_UNUSUAL_TEXT in row["review_reasons"]
        d = tc.get(f"/api/batches/{batch_id}/candidates/{row['candidate_id']}").json()
        assert d["unusual_text"] and "900 employees" not in str(d["criteria"])
        assert d["total"] == "100.00"  # hidden claims never change the score


def test_oversized_file_is_listed_not_scored(engine):
    tc, app, _ = make_client(engine, max_upload_mb=0)
    with tc:
        r = tc.post("/api/batches", files=[("files", ("Big.pdf", pdf(), "application/pdf"))])
        batch_id = r.json()["batch_id"]
        un = tc.get(f"/api/batches/{batch_id}/unreadable").json()
        assert un["files"][0]["file_name"] == "Big.pdf" and "upload limit" in un["files"][0]["reason"]
        assert tc.get(f"/api/batches/{batch_id}/status").json()["complete"]


def test_no_files_and_missing_ai_key_are_rejected(engine):
    tc, _, _ = make_client(engine)
    with tc:
        assert tc.post("/api/batches", files=[]).status_code in (400, 422)

    def broken():
        raise llm.LLMError("GEMINI_API_KEY is not set")

    app = create_app(settings(), engine=engine, client_factory=broken)
    with TestClient(app) as tc2:
        r = tc2.post("/api/batches", files=[("files", ("a.pdf", pdf(), "application/pdf"))])
        assert r.status_code == 503 and "not configured" in r.json()["detail"]


def test_quota_failure_is_listed_then_retry_assesses_it(engine):
    quota = FakeClient([PermissionError("quota")])
    tc, app, _ = make_client(engine, client=quota)
    with tc:
        batch_id = upload(tc, app, [("Jane Sample.pdf", pdf())])
        un = tc.get(f"/api/batches/{batch_id}/unreadable").json()["files"]
        assert un[0]["reason"] == pipeline.REASON_QUOTA
        assert tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"] == []

        app.state.runner._client = RoutingClient()  # quota reset
        assert tc.post(f"/api/batches/{batch_id}/retry").json()["queued"] == 1
        app.state.runner.wait(batch_id, timeout=30)
        rows = tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"]
        assert [r["total"] for r in rows] == ["100.00"]
        assert tc.get(f"/api/batches/{batch_id}/unreadable").json()["files"] == []


def test_files_left_mid_processing_get_a_reason_on_startup(engine):
    batch_id, ids = pipeline.create_batch_with_files(engine, [("Stuck.pdf", b"%PDF")])
    tc, _, _ = make_client(engine)
    with tc:
        un = tc.get(f"/api/batches/{batch_id}/unreadable").json()
        assert un["files"][0]["reason"] == REASON_INTERRUPTED and un["complete"]


def test_route_handlers_contain_no_scoring_logic():
    src = Path(__file__).resolve().parents[1] / "app" / "api" / "routes.py"
    tree = ast.parse(src.read_text())
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    imported |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    forbidden = {"app.core.scoring", "app.core.ranking", "app.core.dates", "app.core.rules",
                 "app.core.verify", "app.core.extract"}
    assert not imported & forbidden
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    assert not names & {"score_candidate", "rank", "build_ranking", "POINTS"}


def test_same_file_twice_in_one_upload_is_assessed_twice_with_one_ai_call(engine):
    tc, app, fake = make_client(engine)
    data = pdf()
    with tc:
        batch_id = upload(tc, app, [("Jane Sample.pdf", data), ("Jane Sample (1).pdf", data)])
        st = tc.get(f"/api/batches/{batch_id}/status").json()
        assert st["assessed"] == 2, st["files"]
        assert len(fake.calls) == 1


def test_status_and_unreadable_carry_what_the_upload_screen_shows(done_batch):
    tc, batch_id, _ = done_batch
    st = tc.get(f"/api/batches/{batch_id}/status").json()
    assert st["evaluation_date"] == "2026-12-16"
    by_name = {f["file_name"]: f for f in st["files"]}
    jane = by_name["Jane Sample.pdf"]
    assert (jane["total"], jane["group"], jane["page_count"], jane["candidate_name"]) == ("100.00", 1, 1, "Jane Q. Sample")
    assert jane["has_unusual_text"] is False and jane["needs_review"] is False and jane["uploaded_at"]
    broken = by_name["Broken résumé.pdf"]
    assert broken["total"] is None and broken["group"] is None and broken["reason"]
    un = tc.get(f"/api/batches/{batch_id}/unreadable").json()
    assert un["files"][0]["uploaded_at"] and un["retryable"] == []
