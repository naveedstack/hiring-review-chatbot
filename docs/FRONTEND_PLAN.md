# Frontend plan: connect the existing screens to the API

The screens already exist in `frontend/` (Next.js 16.5, React 19.3, Tailwind 4), built from the
Google Stitch designs in `frontend/designs/ui_screens/` on placeholder data (`src/lib/mock-data.ts`).
They type-check and lint clean. Each screen's view component takes its data as props, and only page
and layout files import the placeholder data. The work is therefore a data layer, real
upload/progress/chat behaviour, and loading, empty and error states. It is not a redesign.

**Rule carried over from the backend:** the browser only displays. It never computes a rating,
point, gate, total or rank, and never re-rounds a number. The API sends totals as strings
("67.50"), and the UI shows them as sent.

## Phases

| # | Phase | Status | Depends on |
|---|---|---|---|
| F0 | Foundations: API client, mapping layer, current batch, polling, app shell | ⏳ | backend Phase 5 |
| F1 | Upload & processing | ⏳ | F0 |
| F2 | Ranking table | ⏳ | F0 |
| F3 | Candidate detail | ⏳ | F0 |
| F4 | Could not be assessed | ⏳ | F0 |
| F5 | Chat with citations | ⏳ | F0, backend Phase 6 |
| F6 | Scoring rules page, unbuilt features, polish | ⏳ | F1–F5 |
| F7 | End-to-end check and screen-recording run | ⏳ | F6 |
| F8 | Docs | ⏳ | F7 |

Optional features (corrections, Excel export, duplicate detection) come after F8 (backend Phase 10).

## Decisions (proposed, need approval)

| # | Decision | Why |
|---|---|---|
| FD1 | **The browser calls FastAPI directly** (`NEXT_PUBLIC_API_URL`, default `http://127.0.0.1:8000`). The backend already allows `http://localhost:3000` (CORS). There are no Next.js API routes or server-side fetching. | All data is per batch, changes while processing, and lives in the backend. Fetching on the client also avoids Next 16 Cache Components prerender rules for uncached data (`messages/blocking-route.md`). |
| FD2 | **No new dependencies.** Plain `fetch`, plus one small `usePolling` hook. `XMLHttpRequest` only for the upload, to show upload progress. | CLAUDE.md asks before adding dependencies. SWR or TanStack Query would add one for little gain. |
| FD3 | **Current batch** is kept in a React context in the app shell and remembered in `localStorage`. The top-bar batch chip becomes a menu listing `GET /api/batches`. With no batch yet, every screen points to Upload. | It works on every page without `useSearchParams` (which needs Suspense under Cache Components). |
| FD4 | Pages stay server components that render a client "live" view. The candidate route reads its id with `useParams` inside `<Suspense>`. `generateStaticParams` (placeholder ids) is removed. | Follows the Next 16 docs (`messages/next-prerender-client-hook.md`). |
| FD5 | Features not built yet (**Export to Excel**, **Correct a rating**) are hidden until optional Phase 10, not shown as dead buttons. The design-preview toggle on Upload ("Processing / Empty / Error") is replaced by the real states. | No UI may suggest something that doesn't happen. |
| FD6 | Points, totals and combined AR are **strings from the API**, shown as received. The placeholder code that computed combined AR in the browser is removed. | Single source of truth (core rule). |

## F0: Foundations

- `src/lib/api.ts`: typed fetch functions for every endpoint, with backend response types in
  snake_case as returned. `ApiError` carries `status` and `detail`. "Backend not reachable" gets its
  own message, naming the URL.
- `src/lib/adapters.ts`: backend response → existing UI types (`RankingRow`, `CandidateDetail`, …).
  Pure functions with no formatting logic beyond renaming and grouping. Types updated where the API is
  more exact:
  - points and totals → `string`;
  - `calculatedMonths` → `calculatedTenure: string` ("93 months", "72–83 months");
  - `rank` → number plus group.
- `src/lib/batch-context.tsx`: `BatchProvider` (current batch id, summary, `refresh()`), and
  `useBatch()`.
- `src/lib/use-polling.ts`: fetch every N seconds while a condition holds (batch not complete,
  answer running); stops when the tab is hidden.
- Shell:
  - TopBar: batch menu and evaluation date.
  - Sidebar: assessed and could-not-be-assessed counts from the current batch.
  - Footer: batch id.
- Shared states: `LoadingState`, `EmptyState` (no batch → "Upload resumes"), `ErrorState` (API down,
  404 batch, 503 AI not configured).
- `frontend/.env.local.example` with `NEXT_PUBLIC_API_URL`.

**Small backend additions** (read models only, in `app/services/views.py`; no scoring change):
- status files gain `page_count`, `total`, `group`, `needs_review` and `has_unusual_text`, for the
  upload table's columns;
- the unreadable list gains `uploaded_at`;
- the batch summary gains `evaluation_date`.

Tests are added to `test_api.py`.

## F1: Upload & processing (`/upload`)

- Dropzone → `POST /api/batches` (multipart `files`), with an upload progress bar via XHR. On
  success the batch becomes current and status is polled every 2 s until `complete`.
- Progress bar: processed / total. Counters: uploaded, assessed, processing, could not be assessed.
- Files table: each row from `status.files`:
  - assessed → total and group;
  - processing → reading or extracting;
  - not assessed → reason;
  - "unusual text" badge.
- Could-not-be-assessed panel: the same reasons, never a score.
- Errors:
  - network failure;
  - 413 too many files;
  - 503 AI key not configured.

  In every case the message says exactly what was and wasn't uploaded.
- "Retry failed files" button (`POST /retry`), shown only when some files failed because of the AI
  (quota or provider error).

## F2: Ranking (`/ranking`)

- `GET /ranking` → rows in backend order. Group 1 rows first, under a heading, as the backend
  already sorts them.
- Existing columns: materials invoicing (rating + points), AR follow-through, combined AR,
  payroll, vendor AP (rating, 0 pts), degree gate, Excel gate, total (2 dp), needs review with its
  reasons on hover or focus.
- Header line: "N files reviewed: A assessed, U could not be assessed (view list)".
- Existing client-side filters keep working (group, gates, needs review, name search). They only
  hide rows and never re-rank them. Rank numbers stay the backend's.
- Shows "Processing — ranking is partial" while the batch isn't complete.

## F3: Candidate detail (`/candidates/[id]`)

- `GET /candidates/{cid}`. For each criterion card:
  - rating, points and missing facts;
  - the code's explanation;
  - the verbatim quote with file · section · page;
  - the job (title, employer, dates as written next to the calculated tenure);
  - "considered but not counted" items (short job, not tied to a job, oversight…) with their reason.
- Work history: dates as written | calculated tenure | qualifies / excluded by tenure.
- Gate cards: status, reason, supporting quotes.
- Panels:
  - unusual text: hidden or instruction-like text, as reported;
  - needs-review reasons;
  - verification summary: quotes verified, dropped with reasons, adjustments, shown in a
    collapsible "How this was checked" section.
- A file that couldn't be assessed shows its reason only. There is no score and no criteria.
- "Ask about this candidate" link → Chat, with this candidate selected.

## F4: Could not be assessed (`/could-not-be-assessed`)

- `GET /unreadable` → file name exactly as uploaded, reason, uploaded at.
- Header: "U of N files could not be assessed. They are never scored or ranked."
- Retry button for AI-failure reasons only (same rule as F1).

## F5: Chat (`/chat`)

- Scope bar: whole batch | one candidate (picker from the ranking list, plus files that couldn't be
  assessed).
- `POST /ask` with `candidate_id` when the scope is one candidate. If the answer comes back
  `running`, poll `GET /answers/{id}` and show progress ("Checked 23 of 50 resumes").
- New generic answer view (replaces the placeholder `single` and `batch` message shapes):
  - batch: the header line ("Reviewed N resumes: A assessed, U could not be assessed"), then how the
    question was understood (`interpretation`);
  - claims grouped by label: Documented (open), Uncertain (open), Not found (collapsed, with a
    count). Each claim shows the candidate name and file, section and page, the excerpt, and any note;
  - "1 claim removed because its quote was not found in the resume" when `removed_claims > 0`;
  - could-not-be-assessed list for batch answers;
  - `clarify` → candidate buttons that re-ask with that `candidate_id`;
  - `refused` → the refusal text;
  - 409 → "Batch still processing"; failed → the error message.
- History list from `GET /answers`; clicking an item loads it.
- Suggested questions: the brief's two examples plus "Who has used SAP?" and "Who meets both gates?".
- Chat is read-only. The UI says that nothing asked here changes a score.

## F6: Scoring rules, unbuilt features, polish

- `/scoring-rules`: static content from `docs/Scoring Rules` (already built). Evaluation date from
  the API.
- Hide Export and Corrections (FD5). Remove `mock-data.ts` and every import of it. A lint/grep check
  confirms none is left.
- Accessibility: status is never shown by colour alone (already in the design system). Focus states,
  keyboard use of drawers, toggles and menus.
- Long lists: the ranking (161 rows) and the chat Not-found list (up to 161) stay fast.
  Not-found claims are collapsed and rendered only when opened.

## F7: End-to-end check

- `npx tsc --noEmit`, `npm run lint`, `npm run build` (Cache Components prerender errors surface here).
- Real run, backend (`uvicorn`) plus frontend (`next dev`):
  1. Upload all 162 sample PDFs. Check live progress, then 161 assessed and 1 listed with its reason.
  2. Ranking matches `backend/data/ranking_latest.txt` row for row (ranks, totals, gates).
  3. Candidate detail for 3 candidates (top, Group 2, needs review): quotes match the PDFs.
  4. Chat: one single-candidate question and one batch question, with citations. Then the SAP search
     with progress.
  5. Upload the trap files (`backend/tests/fixtures/pdfs/`): unusual text shown, scores unchanged,
     unreadable files listed.
  6. Stop the backend: every screen shows "API not reachable", not a blank page.
- This run doubles as the rehearsal for the 3–5 minute screen recording the brief asks for.

## F8: Docs

- README: frontend setup (`npm install`, `.env.local`, `npm run dev`) and how to run both together.
- NOTES: anything learned in F7.
