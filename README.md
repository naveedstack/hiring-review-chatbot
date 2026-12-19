# Resume review chatbot: Excel & Cost Accountant

Upload a batch of resume PDFs. The app reads them, ranks the candidates against the Scoring Rules,
and answers questions about one candidate or the whole batch. Every answer cites the file and
section it came from.

**Core rule:** the AI only extracts facts, each with a verbatim quote. Deterministic Python checks
every quote against the resume, then computes every rating, point, gate, total and rank.
`app/core/dates.py`, `scoring.py` and `ranking.py` import no AI code, and a test enforces this.

## Run it

Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/) (or pip), and a Gemini or OpenAI API key.

```bash
# 1. Install (from the repo root)
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r backend/requirements.txt
#    Intel Macs: add  --only-binary cryptography --only-binary pymupdf  (no source builds)

# 2. Configure
cp .env.example .env        # then set GEMINI_API_KEY (or OPENAI_API_KEY with LLM_PROVIDER=openai)

# 3. Start the API (from backend/)
cd backend
../.venv/bin/uvicorn app.main:app --reload     # http://127.0.0.1:8000/docs

# 4. Tests (no network, no API key needed)
../.venv/bin/python -m pytest
```

### Environment variables (`.env` in the repo root)

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | `gemini` or `openai` |
| `LLM_MODEL` | `gemini-3.5-flash-lite` for Gemini | Model id. Required for OpenAI. |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` | (none) | Key for the chosen provider |
| `DATABASE_URL` | SQLite file `backend/data/app.db` | Set a Postgres URL only when deploying |
| `MAX_CONCURRENCY` | `4` | Files processed in parallel (the AI rate limit still applies) |
| `CORS_ORIGINS` | `http://localhost:3000` | Frontend origin(s), comma-separated |
| `MAX_UPLOAD_MB` / `MAX_FILES` | `10` / `500` | Per-file size and per-upload count limits |
| `PROMPT_VERSION` | `v1` | Part of the extraction cache key. Change it after editing prompts. |

The free Gemini tier is paced at 12 requests a minute. A first run over the 162 sample resumes
takes about 14 minutes. Results are cached by file hash, model and prompt version, so later runs
re-score in seconds with no AI calls.

## API

| Endpoint | What it does |
|---|---|
| `POST /api/batches` | Upload many files (`files` form field). Returns `batch_id` at once; processing continues in the background. |
| `GET /api/batches/{id}/status` | Progress for each file and counts |
| `GET /api/batches/{id}/ranking` | Ranked rows: invoicing, AR follow-through, combined AR, payroll, vendor AP (0 pts), both gates, total to 2 decimals, needs-review reasons |
| `GET /api/batches/{id}/unreadable` | Files that could not be assessed, each with its reason (never scored) |
| `GET /api/batches/{id}/candidates/{cid}` | Full evidence: each criterion's rating, points, missing facts, quote, section, page, job, dates as written and calculated months; gates; unusual text |
| `POST /api/batches/{id}/ask` | `{"question": "...", "candidate_id": optional}`. Answers with claims labelled Documented / Uncertain / Not found in reviewed documents. |
| `GET /api/batches/{id}/answers[/{answer_id}]` | Q&A history; poll a long-running batch search |
| `POST /api/batches/{id}/retry` | Re-run files that failed only because of the AI (e.g. the daily quota) |
| `GET /api/health` | Health check |

## Scripts (from `backend/`)

```bash
../.venv/bin/python -m scripts.run_extraction --all --details    # score the sample folder, print the ranking
../.venv/bin/python -m scripts.ingest_report "../docs/Sample Resumes"   # readability report per PDF
../.venv/bin/python -m scripts.make_trap_fixtures                # write the synthetic trap PDFs
```

## Layout

```
backend/app/core/      pure logic: ingest, normalize, sections, dates, rules, scoring, ranking,
                       names, verify, prompts, schemas, extract, qa, llm (the only AI-SDK import)
backend/app/db/        SQLModel tables and all database access (SQLite now, Postgres later)
backend/app/services/  pipeline, background runner, Q&A orchestration, API read models
backend/app/api/       thin FastAPI routes
backend/tests/         430 tests: scoring, dates, ranking, verification, API, Q&A, injection traps
docs/                  PRD, assumptions (every interpretation of the rules), backend plan
```

See [NOTES.md](NOTES.md) for bias and accuracy handling and next steps, and
[docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) for every interpretation of the Scoring Rules.
