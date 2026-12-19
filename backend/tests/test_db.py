"""Storage layer tests on in-memory SQLite (and one on-disk file in a temp folder)."""

import pytest
from sqlalchemy import inspect, text

from app.config import DEFAULT_SQLITE_PATH, get_settings
from app.core.ingest import IngestResult, PageSpan, UnusualText
from app.core.scoring import CandidateFacts, DutyFact, EducationFact, ExcelFact, JobFact, facts_from_dict, score_candidate
from app.core.sections import detect_sections
from app.db import repo
from app.db.engine import init_db, make_engine, normalize_url, session_scope
from app.db.models import (
    BATCH_DONE,
    BATCH_PROCESSING,
    FILE_ASSESSED,
    FILE_EXTRACTING,
    FILE_NOT_ASSESSED,
    RUN_FAILED,
    RUN_OK,
)

TEXT = "Jane Sample\n\nEXPERIENCE\nBilling Clerk, Example Metals Mar 2021 - Present\nIssued customer invoices for steel."


@pytest.fixture
def engine():
    e = make_engine("sqlite://")
    init_db(e)
    return e


def ingest_result(sha="a" * 64, readable=True, reason=None, name="Jane Sample.pdf"):
    return IngestResult(
        file_name=name, sha256=sha, readable=readable, reason=reason, page_count=1 if readable else 0,
        text=TEXT if readable else "", pages=[PageSpan(1, 0, len(TEXT))] if readable else [],
        sections=detect_sections(TEXT) if readable else [],
        unusual=[UnusualText("hidden_white_text", 1, "issued customer invoices for steel coil")],
        hidden_chars_removed=38, invisible_chars=2,
    )


# --- engine / config ----------------------------------------------------------------------------


def test_default_database_is_sqlite_file_in_backend_data(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    url = get_settings().database_url
    assert url == f"sqlite:///{DEFAULT_SQLITE_PATH}"
    assert DEFAULT_SQLITE_PATH.parts[-3:] == ("backend", "data", "app.db")


def test_env_comment_is_not_part_of_database_url(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "   # empty = SQLite")
    assert get_settings().database_url.startswith("sqlite:///")


def test_file_database_creates_folder_and_tables(tmp_path):
    path = tmp_path / "nested" / "app.db"
    e = make_engine(f"sqlite:///{path}")
    init_db(e)
    assert path.exists()
    names = set(inspect(e).get_table_names())
    assert {"batch", "batchfile", "document", "extractionrun", "candidatescore", "correction"} <= names
    with e.connect() as conn:
        assert conn.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1


# --- batches and files --------------------------------------------------------------------------


def test_batch_files_status_and_counts(engine):
    with session_scope(engine) as s:
        b = repo.create_batch(s, file_count=3)
        f1 = repo.add_batch_file(s, b.id, "Jane Sample.pdf", "a" * 64)
        f2 = repo.add_batch_file(s, b.id, "Alelhi Peña.pdf", "b" * 64)
        f3 = repo.add_batch_file(s, b.id, "Elizabeth O_Hara.pdf", "c" * 64)
        repo.set_file_status(s, f1.id, FILE_ASSESSED)
        repo.set_file_status(s, f2.id, FILE_NOT_ASSESSED, "Image-only PDF (no text layer); OCR not applied")
        repo.set_file_status(s, f3.id, FILE_EXTRACTING)
        assert repo.refresh_batch_status(s, b.id).status == BATCH_PROCESSING
        counts = repo.batch_counts(s, b.id)
        assert (counts["assessed"], counts["not_assessed"], counts["extracting"], counts["total"]) == (1, 1, 1, 3)
        repo.set_file_status(s, f3.id, FILE_ASSESSED)
        assert repo.refresh_batch_status(s, b.id).status == BATCH_DONE

    with session_scope(engine) as s:
        names = [f.file_name for f in repo.list_batch_files(s, b.id)]
        assert names == ["Jane Sample.pdf", "Alelhi Peña.pdf", "Elizabeth O_Hara.pdf"]  # exactly as uploaded
        [na] = repo.list_not_assessed(s, b.id)
        assert na.reason.startswith("Image-only PDF")


def test_not_assessed_requires_a_reason(engine):
    with session_scope(engine) as s:
        b = repo.create_batch(s)
        f = repo.add_batch_file(s, b.id, "x.pdf", "d" * 64)
        with pytest.raises(ValueError):
            repo.set_file_status(s, f.id, FILE_NOT_ASSESSED)
        with pytest.raises(ValueError):
            repo.set_file_status(s, f.id, "scored_zero")


def test_reason_cleared_when_file_later_assessed(engine):
    with session_scope(engine) as s:
        b = repo.create_batch(s)
        f = repo.add_batch_file(s, b.id, "x.pdf", "d" * 64)
        repo.set_file_status(s, f.id, FILE_NOT_ASSESSED, "Extraction failed")
        assert repo.set_file_status(s, f.id, FILE_ASSESSED).reason is None


# --- documents --------------------------------------------------------------------------------


def test_document_round_trip(engine):
    original = ingest_result()
    with session_scope(engine) as s:
        repo.save_document(s, original)
    with session_scope(engine) as s:
        loaded = repo.load_document(s, original.sha256, "Jane Sample.pdf")
    assert loaded == original


def test_same_file_in_two_batches_shares_one_document(engine):
    with session_scope(engine) as s:
        repo.save_document(s, ingest_result())
        repo.save_document(s, ingest_result())  # upsert, no duplicate-key error
        b1, b2 = repo.create_batch(s), repo.create_batch(s)
        repo.add_batch_file(s, b1.id, "Jane Sample.pdf", "a" * 64)
        repo.add_batch_file(s, b2.id, "jane-copy.pdf", "a" * 64)
    with session_scope(engine) as s:
        assert repo.load_document(s, "a" * 64, "jane-copy.pdf").file_name == "jane-copy.pdf"
        assert s.exec(text("SELECT COUNT(*) FROM document")).scalar() == 1


def test_unreadable_document_keeps_reason(engine):
    with session_scope(engine) as s:
        repo.save_document(s, ingest_result(sha="e" * 64, readable=False, reason="Password-protected PDF"))
    with session_scope(engine) as s:
        doc = repo.load_document(s, "e" * 64, "locked.pdf")
    assert (doc.readable, doc.reason) == (False, "Password-protected PDF")


def test_missing_document_is_none(engine):
    with session_scope(engine) as s:
        assert repo.load_document(s, "f" * 64, "x.pdf") is None


# --- extraction cache -------------------------------------------------------------------------


def save_run(s, sha="a" * 64, model="gemini-x", pv="v1", status=RUN_OK, **kw):
    return repo.save_extraction(s, sha256=sha, model=model, prompt_version=pv, status=status,
                                raw={"jobs": []}, facts={"jobs": []}, **kw)


def test_cache_hit_on_same_hash_model_and_prompt_version(engine):
    with session_scope(engine) as s:
        save_run(s, dropped=[{"excerpt": "made up", "why": "not in text"}])
    with session_scope(engine) as s:
        run = repo.get_cached_extraction(s, "a" * 64, "gemini-x", "v1")
        assert run is not None and run.dropped[0]["why"] == "not in text"


@pytest.mark.parametrize("key", [("b" * 64, "gemini-x", "v1"), ("a" * 64, "gpt-y", "v1"), ("a" * 64, "gemini-x", "v2")])
def test_cache_miss_when_any_part_of_the_key_changes(engine, key):
    with session_scope(engine) as s:
        save_run(s)
    with session_scope(engine) as s:
        assert repo.get_cached_extraction(s, *key) is None


def test_failed_run_is_never_served_and_retry_overwrites_it(engine):
    with session_scope(engine) as s:
        save_run(s, status=RUN_FAILED, error="invalid JSON after retry")
    with session_scope(engine) as s:
        assert repo.get_cached_extraction(s, "a" * 64, "gemini-x", "v1") is None
        save_run(s, status=RUN_OK)
    with session_scope(engine) as s:
        run = repo.get_cached_extraction(s, "a" * 64, "gemini-x", "v1")
        assert run is not None and run.error is None
        assert s.exec(text("SELECT COUNT(*) FROM extractionrun")).scalar() == 1


# --- scores -----------------------------------------------------------------------------------


def sample_facts():
    duty = DutyFact("customer_invoicing", "personal", "job_duty", "Issued customer invoices for steel.",
                    invoice_subject="materials", section="EXPERIENCE", page=1)
    return CandidateFacts(
        jobs=(JobFact("Example Metals", "Billing Clerk", "Mar 2021", "Present", "Mar 2021 - Present", (duty,)),),
        education=(EducationFact("B.S. in Accounting", "bachelor", major_text="Accounting"),),
        excel=(ExcelFact("pivot_tables", "PivotTables"), ExcelFact("vlookup", "VLOOKUP")),
    )


def test_facts_round_trip_through_json(engine):
    facts = sample_facts()
    with session_scope(engine) as s:
        repo.save_extraction(s, sha256="a" * 64, model="gemini-x", prompt_version="v1", status=RUN_OK,
                                   facts=repo.to_jsonable(facts))
    with session_scope(engine) as s:
        stored = repo.get_cached_extraction(s, "a" * 64, "gemini-x", "v1").facts
    assert facts_from_dict(stored) == facts
    assert score_candidate(facts_from_dict(stored)).total == score_candidate(facts).total == 6500


def test_score_snapshot_save_list_and_replace(engine):
    score = score_candidate(sample_facts())
    with session_scope(engine) as s:
        b = repo.create_batch(s)
        f = repo.add_batch_file(s, b.id, "Jane Sample.pdf", "a" * 64)
        other = repo.add_batch_file(s, b.id, "unreadable.pdf", "b" * 64)
        repo.set_file_status(s, f.id, FILE_ASSESSED)
        repo.set_file_status(s, other.id, FILE_NOT_ASSESSED, "Not a PDF")
        repo.save_score(s, batch_file_id=f.id, candidate_name="Jane Q. Sample", family_name="Sample",
                        total=score.total, both_gates_met=score.both_gates_met,
                        needs_review=score.needs_review, score=repo.to_jsonable(score))
    with session_scope(engine) as s:
        [(bf, row)] = repo.list_scores(s, b.id)  # unreadable file is not listed, never scored
        assert (bf.file_name, row.candidate_name, row.total, row.both_gates_met) == (
            "Jane Sample.pdf", "Jane Q. Sample", 6500, True)
        assert row.score["materials_invoicing"]["rating"] == "Yes"
        assert row.score["jobs"][0]["tenure"]["months_min"] == 69
        repo.save_score(s, batch_file_id=f.id, candidate_name="Jane Q. Sample", family_name="Sample",
                        total=1000, both_gates_met=False, needs_review=True, score={})
    with session_scope(engine) as s:
        assert repo.get_score(s, f.id).total == 1000
        assert s.exec(text("SELECT COUNT(*) FROM candidatescore")).scalar() == 1


# --- corrections log --------------------------------------------------------------------------


def test_corrections_are_appended_in_order_and_need_a_reason(engine):
    with session_scope(engine) as s:
        b = repo.create_batch(s)
        f = repo.add_batch_file(s, b.id, "Jane Sample.pdf", "a" * 64)
        repo.add_correction(s, batch_file_id=f.id, target="payroll", old_value="No", new_value="Maybe",
                            reason="Payroll tax filings described on page 2", reviewer="reviewer-1",
                            old_total=6500, new_total=7750)
        repo.add_correction(s, batch_file_id=f.id, target="payroll", old_value="Maybe", new_value="Yes",
                            reason="Confirmed by phone screen", reviewer="reviewer-2")
        with pytest.raises(ValueError):
            repo.add_correction(s, batch_file_id=f.id, target="payroll", old_value="Yes", new_value="No",
                                reason="  ", reviewer="reviewer-1")
    with session_scope(engine) as s:
        log = repo.list_corrections(s, f.id)
    assert [(c.old_value, c.new_value, c.reviewer) for c in log] == [
        ("No", "Maybe", "reviewer-1"), ("Maybe", "Yes", "reviewer-2")]


def test_session_scope_rolls_back_on_error(engine):
    with pytest.raises(RuntimeError):
        with session_scope(engine) as s:
            repo.create_batch(s)
            raise RuntimeError("boom")
    with session_scope(engine) as s:
        assert s.exec(text("SELECT COUNT(*) FROM batch")).scalar() == 0


@pytest.mark.parametrize("given", ["postgres://u:p@host/db?sslmode=require", "postgresql://u:p@host/db?sslmode=require"])
def test_hosted_postgres_urls_use_the_psycopg3_driver(given):
    assert normalize_url(given) == "postgresql+psycopg://u:p@host/db?sslmode=require"


def test_other_urls_are_left_alone():
    for url in ("sqlite://", "sqlite:///x.db", "postgresql+psycopg://u@h/db"):
        assert normalize_url(url) == url
