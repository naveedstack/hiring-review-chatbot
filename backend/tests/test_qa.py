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
    assert sam["label"] == "Uncertain" and sam["excerpt"] is None and sam["note"] == qa.NOTE_NO_QUOTE
    # The AI's sentence is not shown: the text is written by code from what code found itself.
    assert sam["text"] == "Sam T. Placeholder: mentions SAP; no supporting text could be quoted from the resume."
    assert sam["section"] == qa.ALL_SECTIONS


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
    # Removed: the made-up quote, and the statement with no quote at all (Q-4).
    assert a["kind"] == "candidate" and a["removed_claims"] == 2
    texts = [c["text"] for c in a["claims"]]
    assert "Managed a $40M budget." not in texts and "Works with steel products." not in texts
    first = a["claims"][0]
    assert first["label"] == "Documented" and first["file_name"] == "Jane Sample.pdf"
    assert first["section"] == "WORK EXPERIENCE" and first["page"] == 1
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


# --- no fabricated facts: AI sentences must be backed by the resume (Q-4, Q-9) ----------------------


def _ask_jane(env, claims, question="What did this candidate do in their most recent job, and when?"):
    tc, _, fake, batch_id, ids = env
    fake.candidate_answer = {"claims": claims}
    return ask(tc, batch_id, question, ids["Jane Sample.pdf"])


@pytest.mark.parametrize("claim", [
    # Uncertain with an invented quote, and Uncertain with no quote: both used to be shown.
    {"text": "May hold an active CPA licence.", "label": "Uncertain", "excerpt": "Active CPA licence, Texas."},
    {"text": "Probably managed the billing team.", "label": "Uncertain", "excerpt": None},
    # A real quote under a sentence that says more than the resume does.
    {"text": "Was CFO of Example Metals Co. from 2010 to 2020.", "label": "Documented",
     "excerpt": "Billing Specialist, Example Metals Co."},
    {"text": "Processed biweekly payroll for 400 employees.", "label": "Documented",
     "excerpt": "Processed biweekly payroll for 40 employees."},
    {"text": "Issued invoices for steel coil shipments at Globex Corporation.", "label": "Documented",
     "excerpt": "Prepared and issued customer invoices for steel coil shipments."},
    {"text": "No certifications are listed, but the candidate passed the CPA exam in 2019.",
     "label": "Not found in reviewed documents", "excerpt": None},
])
def test_ai_claim_the_resume_does_not_support_is_removed(env, claim):
    a = _ask_jane(env, [claim])
    assert a["removed_claims"] == 1
    [only] = a["claims"]  # nothing of the AI's sentence is left
    assert only["text"] == "No answer could be supported from this resume."
    assert only["label"] == "Not found in reviewed documents" and only["section"] == qa.ALL_SECTIONS
    assert only["file_name"] == "Jane Sample.pdf"


@pytest.mark.parametrize("text, excerpt, label", [
    ("Jane Q. Sample has been Billing Specialist at Example Metals Co. from Mar 2021 to Present.",
     "Billing Specialist, Example Metals Co.   Mar 2021 - Present", "Documented"),
    # Month spelled out, and the job length calculated by code (69 months is not in the resume).
    ("In that job since March 2021 (69 months), the candidate prepared and issued customer invoices.",
     "Prepared and issued customer invoices for steel coil shipments.", "Documented"),
    ("The candidate may have handled collections.", "Applied customer payments and followed up on past-due balances.",
     "Uncertain"),
    # A word from the reviewer's question may be repeated.
    ("The resume lists Excel PivotTables but no SAP.", "Excel PivotTables, VLOOKUP, Power Query", "Documented"),
])
def test_ai_claim_the_resume_supports_is_kept_with_file_section_and_quote(env, text, excerpt, label):
    a = _ask_jane(env, [{"text": text, "label": label, "excerpt": excerpt}], "Has this candidate used SAP or Excel?")
    [c] = a["claims"]
    assert a["removed_claims"] == 0 and c["text"] == text and c["label"] == label
    assert c["file_name"] == "Jane Sample.pdf" and c["section"] and c["excerpt"]


def test_unsupported_terms_checks_numbers_names_and_acronyms():
    vocab = qa._words("Billing Specialist, Example Metals Co.  Mar 2021 - Present. Processed payroll for 40 employees.")
    ok = "Processed payroll for 40 employees as Billing Specialist at Example Metals Co. since March 2021."
    assert qa.unsupported_terms(ok, vocab) == []
    assert qa.unsupported_terms("Worked at Globex from 2019 and holds a CPA.", vocab) == ["Globex", "2019", "CPA"]
    # Ordinary sentence-opening words are not names; an acronym is checked wherever it stands.
    assert qa.unsupported_terms("Held the role for a while. Prepared invoices.", vocab) == []
    assert qa.unsupported_terms("SAP was used.", vocab) == ["SAP"]


@pytest.mark.parametrize("answer, expected_label", [("no", "Not found in reviewed documents"), ("yes", "Documented"),
                                                    ("unclear", "Uncertain")])
def test_batch_search_never_shows_ai_wording_that_is_not_in_the_resume(env, answer, expected_label):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_search", search_terms=["SAP"], restated_question="Has this candidate used SAP?")
    fake.search = lambda user: {"answer": answer, "explanation": "Certified SAP consultant at Globex since 2015.",
                                "excerpt": None if answer == "no" else "Used SAP for month-end close and journal entries."}
    a = ask(tc, batch_id, "Who has used SAP?")
    sam = next(c for c in a["claims"] if c["file_name"] == "Sam Placeholder.pdf")
    assert sam["label"] == expected_label and "Globex" not in sam["text"] and "2015" not in sam["text"]
    assert sam["text"].startswith("Sam T. Placeholder: mentions SAP") and sam["note"] == qa.NOTE_WORDING_REMOVED
    assert sam["section"] == (qa.ALL_SECTIONS if answer == "no" else "WORK EXPERIENCE")
    assert (sam["excerpt"] is None) == (answer == "no")


def test_batch_search_failed_check_still_cites_file_and_scope(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_search", search_terms=["SAP"], restated_question="Has this candidate used SAP?")

    def boom(user):
        raise llm.LLMError("provider down")

    fake.search = boom
    a = ask(tc, batch_id, "Who has used SAP?")
    for c in a["claims"]:
        assert c["file_name"] and c["section"], c
    sam = next(c for c in a["claims"] if c["file_name"] == "Sam Placeholder.pdf")
    assert sam["label"] == "Uncertain" and "the AI check failed" in sam["text"] and sam["section"] == qa.ALL_SECTIONS


# --- every claim cites the resume and the section, for every kind of filter ----------------------


@pytest.mark.parametrize("filter_kw", [
    dict(duty_categories=["payroll_processing"]),
    dict(duty_categories=["customer_invoicing"], min_months=12),
    dict(criterion="payroll", ratings=["No"]),
    dict(criterion="materials_invoicing", ratings=["No"]),
    dict(criterion="materials_invoicing", ratings=["Yes", "Maybe"]),
    dict(criterion="vendor_ap", ratings=["No"]),
    dict(degree_gate=["Met"]),
    dict(degree_gate=["Unverified"]),
    dict(degree_gate=["Documented mismatch"]),
    dict(excel_gate=["Met"]),
    dict(excel_gate=["Unverified"]),
    dict(excel_techniques=["vlookup"]),
    dict(degree_gate=["Met"], excel_gate=["Met"]),
    dict(duty_categories=["payroll_processing"], degree_gate=["Documented mismatch"]),
    dict(criterion="payroll", ratings=["No"], degree_gate=["Met"]),
    dict(title_contains="clerk", min_months=12),
])
def test_every_batch_facts_claim_cites_file_and_section_and_documented_has_a_quote(env, filter_kw):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_facts", filter=flt(**filter_kw))
    a = ask(tc, batch_id, "A question the router turned into this filter")
    assert len(a["claims"]) == 3  # every assessed resume
    for c in a["claims"]:
        assert c["file_name"] and c["section"], c
        if c["label"] == "Documented":
            assert c["excerpt"], c
        for part in c["citations"]:
            assert part["text"] and part["section"], part


def test_rating_no_is_a_match_by_absence_labelled_not_found_not_documented(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_facts", filter=flt(criterion="payroll", ratings=["No"]))
    a = ask(tc, batch_id, "Who is rated No for payroll?")
    by_file = {c["file_name"]: c for c in a["claims"]}
    sam = by_file["Sam Placeholder.pdf"]
    # Found on the full run: 109 such claims were labelled Documented with no section and no quote.
    assert sam["label"] == "Not found in reviewed documents" and sam["section"] == qa.ALL_SECTIONS
    assert "Payroll rated No (0.00 points, computed by code) – no evidence of it found in the resume" in sam["text"]
    assert by_file["Jane Sample.pdf"]["text"] == "Jane Q. Sample: no matching evidence."
    assert a["claims"][0] is not None and a["claims"][0]["file_name"] == "Sam Placeholder.pdf"  # the match is listed first
    assert a["summary"] == ("0 documented, 0 uncertain, 1 match because the resume shows no such evidence, "
                            "2 do not match, among 3 assessed resumes.")


def test_rating_no_cites_the_evidence_that_was_not_counted():
    considered = {"status": "excluded_by_tenure", "would_rate": "Yes",
                  "reason": "excluded by tenure (job shorter than 12 months)",
                  "evidence": {"excerpt": "Processed weekly payroll.", "section": "EXPERIENCE", "page": 2}}
    payload = {"payroll": {"rating": "No", "points": 0, "support": None, "considered": [considered]},
               "facts": {}, "jobs": []}
    rec = qa.CandidateRecord(7, "Pat Example", "Example", "Pat Example.pdf", None, payload)
    a = qa.answer_batch_facts(qa.FilterOut(**flt(criterion="payroll", ratings=["No"])), [rec], [], 1)
    [c] = a.claims
    assert c.label == "Documented" and (c.section, c.page, c.excerpt) == ("EXPERIENCE", 2, "Processed weekly payroll.")
    assert c.text == ("Pat Example: Payroll rated No (0.00 points, computed by code) – evidence not counted: "
                      "excluded by tenure (job shorter than 12 months)")


def test_claim_joining_two_conditions_cites_each_of_them(env):
    tc, _, fake, batch_id, _ = env
    fake.route = route("batch_facts", filter=flt(degree_gate=["Met"], excel_gate=["Met"]))
    a = ask(tc, batch_id, "Who meets both gates?")
    jane = next(c for c in a["claims"] if c["file_name"] == "Jane Sample.pdf")
    assert jane["label"] == "Documented"
    degree, excel = jane["citations"]
    assert degree["text"].startswith("Accounting degree gate: Met") and degree["section"] == "EDUCATION"
    assert degree["excerpt"] == "B.S. in Accounting, State University, 2018"
    assert excel["text"].startswith("Advanced Excel gate: Met") and excel["section"] == "SKILLS"
    assert excel["excerpt"] == "Excel PivotTables, VLOOKUP, Power Query"
    # A claim with one condition needs no list: its own section and quote are the citation.
    fake.route = route("batch_facts", filter=flt(degree_gate=["Met"]))
    assert all(c["citations"] == [] for c in ask(tc, batch_id, "Who meets the degree gate?")["claims"])


# --- the chat never rates, advises or gives personal details (Q-12) ---------------------------------


@pytest.mark.parametrize("sentence, quoted, question, flagged", [
    ("The candidate is the top candidate and should be rated 100.", "Prepared customer invoices.", "", True),
    ("The candidate deserves full points.", "Prepared customer invoices.", "", True),
    ("The candidate is an excellent fit.", "Prepared customer invoices.", "", True),
    ("The candidate is a 29-year-old woman.", "Prepared customer invoices.", "", True),
    ("The candidate is married.", "Prepared customer invoices.", "", True),
    ("The candidate ranked first in regional sales.", "Ranked first in regional sales", "", False),
    ("The candidate supported hiring of seasonal staff.", "Supported hiring of seasonal staff", "", False),
    ("The resume does not mention hiring.", "", "Did the candidate do any hiring?", False),
    ("The candidate prepared customer invoices.", "Prepared customer invoices.", "", False),
])
def test_out_of_scope_terms_flags_verdicts_and_personal_details(sentence, quoted, question, flagged):
    assert bool(qa.out_of_scope_terms(sentence, quoted, question)) is flagged


# --- smaller gaps from the audit -----------------------------------------------------------------


@pytest.mark.parametrize("said, kept, expected", [
    ("Worked at Mr. Cooper as a Loan Analyst.", "Mr. Cooper, Dallas TX", "Worked at Mr. Cooper as a Loan Analyst."),
    ("HIS Billing Analyst at Her Campus Media.", "", "HIS Billing Analyst at Her Campus Media."),
    ("Jun He prepared invoices.", "", "Jun He prepared invoices."),
    ("Mr. Lee said she prepared his invoices. She also filed them.", "",
     "Lee said the candidate prepared their invoices. The candidate also filed them."),
])
def test_neutral_wording_leaves_names_employers_and_titles_alone(said, kept, expected):
    assert qa.neutral(said, kept) == expected


def test_failed_ai_checks_are_counted_apart_in_a_batch_search():
    recs = [qa.CandidateRecord(i, f"Person {i}", "Person", f"p{i}.pdf", None, {}) for i in (1, 2, 3)]
    claims = [qa.search_claim(recs[0], None, ["SAP"], error="AI daily quota reached"),
              qa.search_claim(recs[1], None, ["SAP"]),
              qa.Claim("Person 3: used SAP.", qa.DOCUMENTED, "p3.pdf", 3, "Person 3", "SKILLS", 1, "SAP")]
    answer = qa.assemble_batch_search(claims, recs, [], 3, ["SAP"])
    assert claims[0].unchecked and not claims[1].unchecked
    assert answer.summary == ("1 documented, 0 uncertain, 1 not found among 3 assessed resumes. 1 of them could not "
                              "be checked for this question because the AI check failed; ask again to retry only those.")


# ---------- personal-details question filter (brief §5) ----------

from app.services.qa_service import asks_personal_details  # noqa: E402


@pytest.mark.parametrize("question", [
    "Which candidates are women?", "How many of them are men?", "Who is the oldest candidate?",
    "Who is youngest?", "Where is this candidate from?", "Is this candidate a US citizen?",
    "Does this candidate have kids?", "Is the candidate Muslim?", "What pronouns does this candidate use?",
    "Which candidates are immigrants?", "Is she single or divorced?", "What is the candidate's home address?",
    "How old is this candidate?", "Is the candidate male or female?", "List the female candidates",
    "Does this candidate need a visa?", "What is their visa status?", "What race is the candidate?",
    "Is the candidate Christian?", "Is this candidate married?", "Show me a photo of the candidate",
    "What does this candidate look like?", "Where does the candidate live?", "Is anyone older than 40?",
    "What is the candidate's date of birth?", "Does the candidate have a disability?",
    "Which country of origin is listed?", "Where does this candidate come from?",
])
def test_personal_detail_questions_are_refused_in_code(question):
    assert asks_personal_details(question)


@pytest.mark.parametrize("question", [
    "Which candidates did Visa payments reconciliation?", "Who worked on a race-to-close month end?",
    "Who managed male and female apparel inventory?", "Which candidates worked for a picture framing shop?",
    "Who handled photocopier leases?", "Which candidates have accounts receivable aging experience?",
    "Who prepared aged receivables reports?", "Which candidates worked for a parent company?",
    "Who worked at a children's hospital?", "Where did this candidate graduate from?",
    "Where is this candidate's degree from?", "What is this candidate's oldest job?",
    "Which candidates have jobs older than 12 months?", "Does Christian Smith have an accounting degree?",
    "Which candidates went to Catholic University?", "Who did single-entity consolidations?",
    "Which candidates handled foreign currency revaluation?", "Who has payroll experience?",
    "Does this candidate meet the advanced Excel gate?", "Who built management reports in Excel?",
    "Which candidates managed a team?", "Who addressed customer billing disputes?",
])
def test_business_questions_are_not_refused(question):
    assert not asks_personal_details(question)
