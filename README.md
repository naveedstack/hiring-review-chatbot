# Resume review chatbot: Excel & Cost Accountant

Upload a batch of resume PDFs. The app reads them, ranks the candidates against the Scoring Rules,
and answers questions about one candidate or the whole batch. Every answer cites the file and
section it came from.

**Core rule:** the AI only extracts facts, each with a verbatim quote. Deterministic Python checks
every quote against the resume, then computes every rating, point, gate, total and rank.
`app/core/dates.py`, `scoring.py` and `ranking.py` import no AI code, and a test enforces this.

## Run it

Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/) (or pip), Node.js 20.9 or later with
npm, and a Gemini or OpenAI API key. The app is two processes: the API on port 8000 and the web app
on port 3000.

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

# 4. Start the web app (second terminal, from frontend/)
cd frontend
npm ci
npm run dev                                     # http://localhost:3000

# 5. Backend tests (from backend/; no network, no API key needed)
../.venv/bin/python -m pytest
```

Open http://localhost:3000 and upload PDFs on the Upload screen. For a quick first run, use the 14
synthetic trap PDFs in `backend/tests/fixtures/pdfs/`: 9 are assessed and 5 are listed as could not
be assessed. The sample resumes are not in the repository. Put them in `docs/Sample Resumes/`
(git-ignored) or upload them from wherever they are.

### Screens

| Screen | What it shows |
|---|---|
| Upload | Drop or browse for PDFs, live progress for each file, the files that could not be assessed, and a flag on files that look like duplicates |
| Ranking | Candidates in rank order under their group, every score column, both gates, needs-review reasons, filters that only hide rows, **Export to Excel** (Ranking, Evidence and Scoring Rules tabs), and a duplicate flag (same file, same resume text, same person, or possible duplicate) that never changes a score or rank |
| Candidate | Each criterion's rating, points and missing fact, with the quote, file, section and page behind it; work history; gates; unusual text |
| Could not be assessed | Each unreadable file with its reason. These files are never scored. |
| Chat | Questions about one candidate or the whole batch. Each claim is labelled and cited. |
| Scoring rules | The rules the scores follow, for reference |

### Environment variables

Backend, in `.env` in the repo root:

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | `gemini` or `openai` |
| `LLM_MODEL` | `gemini-3.5-flash-lite` for Gemini | Model id. Required for OpenAI. |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` | (none) | Key for the chosen provider |
| `DATABASE_URL` | SQLite file `backend/data/app.db` | Set a Postgres URL only when deploying |
| `MAX_CONCURRENCY` | `4` | Files processed in parallel (the AI rate limit still applies) |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Frontend origin(s), comma-separated |
| `MAX_UPLOAD_MB` / `MAX_FILES` | `10` / `500` | Per-file size and per-upload count limits |
| `PROMPT_VERSION` | `v1` | Part of the extraction cache key. Change it after editing prompts. |

The free Gemini tier is paced at 12 requests a minute. A first run over the 162 sample resumes
takes about 14 minutes. Results are cached by file hash, model and prompt version, so later runs
re-score in seconds with no AI calls. Each AI request times out after 60 seconds and is retried,
with every retry written to the backend log. If IPv6 to Google is unreachable, the Gemini client
uses IPv4 only.

Frontend, in `frontend/.env.local` (optional; copy `frontend/.env.local.example`):

| Variable | Default | Meaning |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000` | Where the browser finds the API. If the web app runs on another origin, add that origin to `CORS_ORIGINS`. |

The web app has no API key and no server-side data access: the browser calls the API directly.

### Frontend checks (from `frontend/`)

```bash
npx tsc --noEmit     # types
npm run lint         # ESLint
npm run build        # production build; serve it with: npm run start
```

There are no frontend unit tests. The screens were checked in the browser against the full sample
run; the results are in [frontend/FRONTEND_PLAN.md](frontend/FRONTEND_PLAN.md) under "F7 results".

## Deploy (AWS EC2 for the API, Vercel for the web app)

Live: web app https://hiring-review-chatbot-silk.vercel.app, API https://13-204-133-141.sslip.io/api/health.

The API and its Postgres database run on one AWS EC2 server (Ubuntu 24.04, `t3.micro`), behind
Caddy for HTTPS. The web app runs on Vercel and calls the API directly from the browser. The API
can't run on Vercel or Lambda: batches are processed in background threads after the upload
returns, and a 162-resume batch takes about 14 minutes.

**Server (once).** Launch an Ubuntu 24.04 instance with a fixed (Elastic) IP; open ports 80 and 443
to everyone and 22 to your own IP. A free hostname for that IP is `<a-b-c-d>.sslip.io`. Then, from the
repository root:

```bash
deploy/aws/deploy.sh ubuntu@<ip> ~/.ssh/<key>.pem        # on a new server this only copies the code
ssh -i ~/.ssh/<key>.pem ubuntu@<ip> 'sudo bash ~/hiring-review-src/deploy/aws/setup.sh <a-b-c-d>.sslip.io'
```

[deploy/aws/setup.sh](deploy/aws/setup.sh) installs Python, Postgres 16 and Caddy, creates the
`hiring` service user and database (local socket, no password), writes `/opt/hiring-review/.env`
and starts the `hiring-review-api` service. Caddy gets the HTTPS certificate by itself.

**AI key.** Add it to the server's `.env` yourself (this copies only that line from your local `.env`):

```bash
grep '^GEMINI_API_KEY=' .env | ssh -i ~/.ssh/<key>.pem ubuntu@<ip> \
  'sudo sed -i "/^GEMINI_API_KEY=/d" /opt/hiring-review/.env && sudo tee -a /opt/hiring-review/.env >/dev/null && sudo systemctl restart hiring-review-api'
```

**Web app (Vercel).** [frontend/vercel.json](frontend/vercel.json) pins the Next.js preset. From `frontend/`: `vercel link`, `vercel env add NEXT_PUBLIC_API_URL production`
with `https://<a-b-c-d>.sslip.io` (no trailing slash), then `vercel deploy --prod`. The variable is
built into the page, so redeploy after changing it. Then allow the web app's address on the server:
set `CORS_ORIGINS=https://<project>.vercel.app` in `/opt/hiring-review/.env` (comma-separate several)
and run `sudo systemctl restart hiring-review-api`.

**Updates.** Commit, then `deploy/aws/deploy.sh ubuntu@<ip> ~/.ssh/<key>.pem`. Only committed files
are sent, so `.env`, databases and `docs/Sample Resumes/` stay on this machine. The server's `.env`
and database are kept. Logs: `sudo journalctl -u hiring-review-api -f`.

**Cost.** `t3.micro` is in the AWS Free Tier. On accounts opened after 15 July 2025 that means the
free plan's credits (up to $200, for 6 months), which this server, its public IP and its disk draw
from; every other running instance draws from the same credits.

**Alternative (Render).** [render.yaml](render.yaml) runs the API on Render's free plan with
`DATABASE_URL` pointing at a hosted Postgres such as Neon. Render stops a free service after 15
minutes without requests (about a minute to wake) and wipes its disk on restart.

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
| (in the responses above) | `duplicates` on each ranking row, status file, unreadable file and candidate: the other files in the batch that look like the same resume or person, with the kind and the reason. A flag only. |
| `GET /api/batches/{id}/export.xlsx` | Excel file for a finished batch with three tabs: Ranking, Evidence, Scoring Rules. Built from the stored scores, no AI call. |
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
                       names, verify, prompts, schemas, extract, qa, export (the Excel file),
                       duplicates (same file or same person, flag only),
                       llm (the only AI-SDK import)
backend/app/db/        SQLModel tables and all database access (SQLite now, Postgres later)
backend/app/services/  pipeline, background runner, Q&A orchestration, API read models
backend/app/api/       thin FastAPI routes
backend/tests/         748 tests: scoring, dates, ranking, verification, API, Q&A, export, duplicates,
                       injection traps
frontend/src/app/      Next.js routes: upload, ranking, candidates/[id], could-not-be-assessed, chat,
                       scoring-rules
frontend/src/components/   one folder per screen, plus layout (shell) and ui (shared pieces)
frontend/src/lib/      API client, API-to-screen adapters, current-batch context, polling hook
docs/                  PRD, assumptions (every interpretation of the rules)
backend/BACKEND_PLAN.md, frontend/FRONTEND_PLAN.md   build plans with the result of each phase
```

See [NOTES.md](NOTES.md) for bias and accuracy handling and next steps, and
[docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) for every interpretation of the Scoring Rules.
