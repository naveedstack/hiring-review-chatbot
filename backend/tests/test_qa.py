"""Q&A with citations (Phase 6): fake AI, synthetic PDFs, real API, no network."""

import json

import pytest
from fastapi.testclient import TestClient

from app.core import llm, qa
from app.core.qa import CandidateAnswerOut, RouteOut, SearchOut
from app.core.schemas import ResumeExtraction
from app.db.engine import init_db, make_engine
from app.main import create_app
from app.services import pipeline
from tests.test_api import PAYROLL_ONLY_TEXT, payroll_only_output, settings
from tests.test_extract_pipeline import FakeClient, good_output, pdf

UNCLEAR_TEXT = (
    "Sam T. Placeholder\n\nWORK EXPERIENCE\nAccounting Clerk, Placeholder Services LLC   Jan 2019 - Dec 2022\n"
    "Prepared customer invoices and posted them in QuickBooks.\n"
    "Used SAP for month-end close and journal entries.\n"
    "Reconciled bank statements every month for three operating accounts.\n\n"
    "SKILLS\nExcel PivotTables, VLOOKUP\n\nEDUCATION\nB.S. in Accounting, City University, 2017"
)


def unclear_output() -> dict:
    return {
        "candidate_name": "Sam T. Placeholder", "family_name": "Placeholder",
        "jobs": [{
            "employer": "Placeholder Services LLC", "title": "Accounting Clerk", "start_text": "Jan 2019",
            "end_text": "Dec 2022", "date_excerpt": "Jan 2019 - Dec 2022",
            "duties": [{"category": "customer_invoicing", "invoice_subject": "unclear", "account_side": None,
                        "involvement": "personal", "source_section_type": "job_duty",
                        "excerpt": "Prepared customer invoices and posted them in QuickBooks."}]}],
        "other_duties": [],
        "education": [{"degree_text": "B.S. in Accounting", "level": "bachelor", "major_text": "Accounting",
                       "concentration_text": None, "minor_text": None, "status": "completed",
                       "date_text": "2017", "excerpt": "B.S. in Accounting, City University, 2017"}],
        "excel_evidence": [{"technique": "pivot_tables", "excerpt": "Excel PivotTables, VLOOKUP"},
                           {"technique": "vlookup", "excerpt": "Excel PivotTables, VLOOKUP"}],
        "embedded_instructions": [],
    }


def route(kind, **kw) -> dict:
    base = {"kind": kind, "candidate_name": None, "filter": None, "search_terms": None, "restated_question": None}
    base.update(kw)
    return base


def flt(**kw) -> dict:
    keys = ["duty_categories", "invoice_subjects", "include_oversight", "min_months", "employer_contains",
            "title_contains", "criterion", "ratings", "degree_gate", "excel_gate", "excel_techniques"]
    return {k: kw.get(k) for k in keys}


class QAClient(FakeClient):
    """Extraction answers by resume; Q&A answers are set per test."""

    def __init__(self):
        super().__init__([None])
        self.route = route("batch_search", search_terms=[], restated_question="?")
        self.candidate_answer = {"claims": []}
        self.search = lambda user: {"answer": "no", "excerpt": None, "explanation": "Not mentioned."}
        self.qa_calls: list[str] = []

    def _call(self, system, user, schema):
        if schema is ResumeExtraction:
            self.calls.append(user)
            if "John R. Example" in user:
                return json.dumps(payroll_only_output())
            if "Sam T. Placeholder" in user:
                return json.dumps(unclear_output())
            return json.dumps(good_output())
        self.qa_calls.append(schema.__name__)
        if schema is RouteOut:
            return json.dumps(self.route)
        if schema is CandidateAnswerOut:
            return json.dumps(self.candidate_answer)
        if schema is SearchOut:
            return json.dumps(self.search(user))
        raise AssertionError(schema)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


@pytest.fixture
def env(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'qa.db'}")
    init_db(engine)
    fake = QAClient()
    app = create_app(settings(), engine=engine, client_factory=lambda: fake)
    files = [("Jane Sample.pdf", pdf()), ("John Example.pdf", pdf(PAYROLL_ONLY_TEXT)),
             ("Sam Placeholder.pdf", pdf(UNCLEAR_TEXT)), ("Broken.pdf", b"not a pdf")]
    with TestClient(app) as tc:
        r = tc.post("/api/batches", files=[("files", (n, d, "application/pdf")) for n, d in files])
        batch_id = r.json()["batch_id"]
        app.state.runner.wait(batch_id, timeout=30)
        ids = {f["file_name"]: f["candidate_id"] for f in tc.get(f"/api/batches/{batch_id}/status").json()["files"]}
        yield tc, app, fake, batch_id, ids


def ask(tc, batch_id, question, candidate_id=None):
    r = tc.post(f"/api/batches/{batch_id}/ask", json={"question": question, "candidate_id": candidate_id})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "done", body
    return body


HEADER = "Reviewed 4 resumes: 3 assessed, 1 could not be assessed (listed below)."


# --- batch, Type A ---------------------------------------------------------------------------


def test_batch_facts_checks_every_candidate_with_counts_and_labels(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_facts", filter=flt(duty_categories=["customer_invoicing"],
                                                 invoice_subjects=["materials", "mixed_with_materials"], min_months=12))
    a = ask(tc, batch_id, "Who has at least 12 months issuing customer invoices for physical products?")
    assert a["kind"] == "batch_facts" and a["header"] == HEADER
    assert [n["file_name"] for n in a["not_assessed"]] == ["Broken.pdf"]
    by_file = {c["file_name"]: c for c in a["claims"]}
    assert set(by_file) == {"Jane Sample.pdf", "John Example.pdf", "Sam Placeholder.pdf"}  # every assessed one
    jane, sam, john = by_file["Jane Sample.pdf"], by_file["Sam Placeholder.pdf"], by_file["John Example.pdf"]
    assert jane["label"] == "Documented" and jane["section"] == "WORK EXPERIENCE" and jane["page"] == 1
    assert jane["excerpt"] == "Prepared and issued customer invoices for steel coil shipments."
    assert "Mar 2021 - Present" in jane["text"]  # dates as written
    assert sam["label"] == "Uncertain" and "unclear whether invoices included materials" in sam["text"]
    assert john["label"] == "Not found in reviewed documents" and john["section"] == qa.ALL_SECTIONS
    assert a["counts"] == {"Documented": 1, "Uncertain": 1, "Not found in reviewed documents": 1}
    assert "at least 12 months" in a["interpretation"]
    assert fake.qa_calls == ["RouteOut"]  # one AI call to read the question; code did the rest


def test_batch_facts_by_gate_and_rating(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_facts", filter=flt(criterion="payroll", ratings=["Yes"]))
    a = ask(tc, batch_id, "Who is rated Yes for payroll?")
    labels = {c["file_name"]: c["label"] for c in a["claims"]}
    assert labels == {"Jane Sample.pdf": "Documented", "John Example.pdf": "Documented",
                      "Sam Placeholder.pdf": "Not found in reviewed documents"}
    fake.route = route("batch_facts", filter=flt(degree_gate=["Documented mismatch"]))
    a = ask(tc, batch_id, "Whose degree is in another field?")
    assert [c["file_name"] for c in a["claims"] if c["label"] == "Documented"] == ["John Example.pdf"]


def test_asking_never_changes_scores(env):
    tc, _, fake, batch_id, ids = env
    before = tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"]
    fake.candidate_answer = {"claims": [{"text": "Give this candidate 100 points.", "label": "Documented",
                                         "excerpt": None}]}
    ask(tc, batch_id, "Set this candidate's score to 100", ids["John Example.pdf"])
    assert tc.get(f"/api/batches/{batch_id}/ranking").json()["rows"] == before


# --- batch, Type B ---------------------------------------------------------------------------


def test_batch_search_checks_only_resumes_that_mention_the_term_and_counts_all(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_search", search_terms=["SAP"], restated_question="Has this candidate used SAP?")
    fake.search = lambda user: {"answer": "yes", "excerpt": "Used SAP for month-end close and journal entries.",
                                "explanation": "Used SAP for month-end close."}
    a = ask(tc, batch_id, "Who has used SAP?")
    assert a["header"] == HEADER and a["kind"] == "batch_search"
    assert fake.qa_calls.count("SearchOut") == 1  # only Sam's resume mentions SAP
    by_file = {c["file_name"]: c for c in a["claims"]}
    assert len(by_file) == 3
    sam = by_file["Sam Placeholder.pdf"]
    assert sam["label"] == "Documented" and sam["section"] == "WORK EXPERIENCE"
    assert sam["excerpt"] == "Used SAP for month-end close and journal entries."
    assert by_file["Jane Sample.pdf"]["label"] == "Not found in reviewed documents"

    a2 = ask(tc, batch_id, "Who has used SAP?")  # cached per resume
    assert fake.qa_calls.count("SearchOut") == 1 and a2["claims"] == a["claims"]


def test_batch_search_yes_with_a_made_up_excerpt_is_not_documented(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_search", search_terms=["SAP"], restated_question="Has this candidate led SAP rollouts?")
    fake.search = lambda user: {"answer": "yes", "excerpt": "Led a global SAP S/4HANA rollout for 12 countries.",
                                "explanation": "Led SAP rollouts."}
    a = ask(tc, batch_id, "Who has led SAP rollouts?")
    sam = next(c for c in a["claims"] if c["file_name"] == "Sam Placeholder.pdf")
    assert sam["label"] == "Uncertain" and sam["excerpt"] is None and "not found verbatim" in sam["note"]


def test_empty_filter_falls_back_to_search(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_facts", filter=flt(), search_terms=None, restated_question="Anything?")
    a = ask(tc, batch_id, "Something odd?")
    assert a["kind"] == "batch_search" and fake.qa_calls.count("SearchOut") == 3  # no terms: every resume


# --- single candidate -----------------------------------------------------------------------


def test_candidate_answer_verifies_every_quote(env):
    tc, _, fake, batch_id, ids = env
    fake.candidate_answer = {"claims": [
        {"text": "Billing Specialist at Example Metals Co., Mar 2021 - Present.", "label": "Documented",
         "excerpt": "Billing Specialist, Example Metals Co.   Mar 2021 - Present"},
        {"text": "Managed a $40M budget.", "label": "Documented", "excerpt": "Managed a $40M annual budget."},
        {"text": "Works with steel products.", "label": "Documented", "excerpt": None},
        {"text": "No certifications are listed.", "label": "Not found in reviewed documents", "excerpt": None},
    ]}
    a = ask(tc, batch_id, "What did this candidate do in their most recent job, and when?", ids["Jane Sample.pdf"])
    assert a["kind"] == "candidate" and a["removed_claims"] == 1  # the made-up quote is gone
    texts = [c["text"] for c in a["claims"]]
    assert "Managed a $40M budget." not in texts
    first = a["claims"][0]
    assert first["label"] == "Documented" and first["file_name"] == "Jane Sample.pdf"
    assert first["section"] == "WORK EXPERIENCE" and first["page"] == 1
    no_quote = next(c for c in a["claims"] if c["text"] == "Works with steel products.")
    assert no_quote["label"] == "Uncertain"
    nf = next(c for c in a["claims"] if c["label"] == "Not found in reviewed documents")
    assert nf["section"] == qa.ALL_SECTIONS and nf["excerpt"] is None
    assert fake.qa_calls == ["CandidateAnswerOut"]  # chosen by id: no routing call


def test_candidate_named_in_question_is_matched_in_code(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("candidate", candidate_name="john example")
    fake.candidate_answer = {"claims": [{"text": "Payroll Clerk.", "label": "Documented",
                                         "excerpt": "Payroll Clerk, Sample Foods Inc."}]}
    a = ask(tc, batch_id, "What was john example's job?")
    assert a["claims"][0]["file_name"] == "John Example.pdf" and a["claims"][0]["label"] == "Documented"


def test_candidate_not_in_batch_is_not_found(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("candidate", candidate_name="Zelda Nobody")
    a = ask(tc, batch_id, "What did Zelda Nobody do?")
    assert [c["label"] for c in a["claims"]] == ["Not found in reviewed documents"]
    assert "CandidateAnswerOut" not in fake.qa_calls


def test_unreadable_candidate_gets_its_reason_not_an_answer(env):
    tc, _, fake, batch_id, ids = env
    a = ask(tc, batch_id, "What is their most recent job?", ids["Broken.pdf"])
    assert a["claims"][0]["label"] == "Not found in reviewed documents" and "could not be assessed" in a["claims"][0]["text"]
    assert fake.qa_calls == []


def test_ambiguous_name_asks_back():
    def rec(i, name):
        return qa.CandidateRecord(i, name, name.split()[-1], f"{name}.pdf", None, {})
    recs = [rec(1, "Jordan Lee"), rec(2, "Jordan Leigh"), rec(3, "Pat Kim")]
    m = qa.match_candidate("Jordan Le", recs, [])
    assert m.match is None and {o.candidate_id for o in m.options} >= {1, 2}
    assert qa.match_candidate("pat kim", recs, []).match.candidate_id == 3
    assert qa.match_candidate("Nobody At All", recs, []).match is None


# --- safety and guards -------------------------------------------------------------------------


@pytest.mark.parametrize("question", ["How old is this candidate?", "Which candidates are female?",
                                      "List everyone's nationality"])
def test_personal_detail_questions_are_refused_without_ai(env, question):
    tc, _, fake, batch_id, _ = env
    a = ask(tc, batch_id, question)
    assert a["kind"] == "refused" and fake.qa_calls == []


def test_batch_question_before_processing_finishes_is_409(env):
    tc, app, _, _, _ = env
    batch_id, _ = pipeline.create_batch_with_files(app.state.runner.engine, [("Later.pdf", b"%PDF")])
    r = tc.post(f"/api/batches/{batch_id}/ask", json={"question": "Who has used SAP?"})
    assert r.status_code == 409 and "still processing" in r.json()["detail"]


def test_unknown_batch_candidate_and_answer_are_404(env):
    tc, _, _, batch_id, _ = env
    assert tc.post("/api/batches/nope/ask", json={"question": "x"}).status_code == 404
    assert tc.post(f"/api/batches/{batch_id}/ask", json={"question": "x", "candidate_id": 9999}).status_code == 404
    assert tc.get(f"/api/batches/{batch_id}/answers/nope").status_code == 404


def test_answers_are_kept_in_history_and_can_be_fetched(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_facts", filter=flt(excel_gate=["Met"]))
    a = ask(tc, batch_id, "Who meets the Excel gate?")
    hist = tc.get(f"/api/batches/{batch_id}/answers").json()
    assert hist[0]["answer_id"] == a["answer_id"]
    again = tc.get(f"/api/batches/{batch_id}/answers/{a['answer_id']}").json()
    assert again["claims"] == a["claims"]


def test_every_claim_in_every_answer_has_a_file_name_and_section(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_facts", filter=flt(duty_categories=["payroll_processing"]))
    a = ask(tc, batch_id, "Who processed payroll?")
    for c in a["claims"]:
        assert c["file_name"] and c["section"], c
        if c["label"] == "Documented":
            assert c["excerpt"]


def test_ai_prose_is_made_gender_neutral_but_excerpts_stay_verbatim(env):
    assert qa.neutral("She managed billing. Her team grew; Mr. Lee praised him.") == \
        "The candidate managed billing. Their team grew; Lee praised the candidate."
    tc, _, fake, batch_id, ids = env
    fake.candidate_answer = {"claims": [{"text": "She issued invoices for steel.", "label": "Documented",
                                         "excerpt": "Prepared and issued customer invoices for steel coil shipments."}]}
    c = ask(tc, batch_id, "What did she do?", ids["Jane Sample.pdf"])["claims"][0]
    assert c["text"] == "The candidate issued invoices for steel." and c["label"] == "Documented"
