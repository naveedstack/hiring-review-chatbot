# Frontend plan: connect the existing screens to the API

The screens in `frontend/` (Next.js 16.5, React 19.3, Tailwind 4) were first built from the
Google Stitch designs in `frontend/designs/ui_screens/` on placeholder data (`src/lib/mock-data.ts`,
now removed). The work in this plan is a data layer, real upload/progress/chat behaviour, and
loading, empty and error states. It is not a redesign. See "Status on 2026-12-19" below for what
is built and what remains.

**Rule carried over from the backend:** the browser only displays. It never computes a rating,
point, gate, total or rank, and never re-rounds a number. The API sends totals as strings
("67.50"), and the UI shows them as sent.

## Phases

**Status key:** ✅ done · 🔄 partly done · ⏳ not started

| # | Phase | Status | Depends on |
|---|---|---|---|
| F0 | Foundations: API client, mapping layer, current batch, polling, app shell | ✅ | backend Phase 5 |
| F1 | Upload & processing | ✅ | F0 |
| F2 | Ranking table | ✅ | F0 |
| F3 | Candidate detail | ✅ | F0 |
| F4 | Could not be assessed | ✅ | F0 |
| F5 | Chat with citations | ✅ | F0, backend Phase 6 |
| F6 | Scoring rules page, unbuilt features, polish | ✅ | F1–F5 |
| F7 | End-to-end check and screen-recording run | ✅ | F6 |
| F8 | Docs | ✅ | F7 |

Optional features (corrections, Excel export, duplicate detection) come after F8 (backend Phase 10).
**Excel export is built (2026-12-19):** the Ranking screen has an Export to Excel button
(`components/ranking/ExportButton.tsx`), disabled until the batch is complete. It downloads the file
the backend builds; nothing is computed in the browser. Checked in the browser on the 162-resume
batch: the click produced the .xlsx with the server's file name. Not exercised in the browser: the
disabled state on a batch still processing and the error message.
**Duplicate detection is built (2026-12-19):** a badge (Same file, Same resume text, Same person or
Possible duplicate) on the Upload, Ranking and Could-not-be-assessed tables, a panel on the Candidate
page that links to the other files with the reason, a "Possible duplicates only" filter and a count
in the Ranking header. The backend decides every match; the browser only shows it. Checked in the
browser on a 7-file batch of trap PDFs with two exact copies, and on the 162-resume batch (no flags).

## Status on 2026-12-19

Checked by reading the code and by running the app (backend plus `next dev`) on the 12 synthetic
trap PDFs in `backend/tests/fixtures/pdfs/`, and then on the 162 sample resumes in F7 (see "F7 results").

| Phase | Built | Remaining |
|---|---|---|
| F0 | `api.ts`, `adapters.ts`, `batch-context.tsx`, `use-polling.ts` (pauses while the tab is hidden), the shell (batch menu, evaluation date, sidebar counts, batch id in the footer), the shared loading, empty and error states, the backend read-model additions with their tests, and `frontend/.env.local.example` (with an exception in `frontend/.gitignore` so it can be committed). | Nothing. |
| F1 | Upload with a progress bar, status polling, counters, files table with status, reason and the unusual-text badge, the could-not-be-assessed panel, and the retry button. Uploading 3 files in the browser gave 2 assessed and 1 listed with its reason. | Nothing to build. Not exercised: the retry button (needs an AI failure) and the 413 and 503 error messages. |
| F2 | Rows in backend order under group headings, every required column, the header line with counts, filters that only hide rows, the needs-review flag with its reasons, and the still-processing note. | Nothing to build. Checked with a synthetic 161-row batch (see F6) and with the real resumes (F7). |
| F3 | Criterion cards (rating, points, missing fact, explanation, quote with file, section and page, job and tenure), considered-but-not-counted items, work history, gate cards, unusual-text panel, quote-check summary, the not-assessed view, and the link to chat. | Nothing to build. |
| F4 | File name as uploaded, reason, upload time, and the retry button for AI failures only. | Nothing to build. Retry not exercised. |
| F5 | Scope bar with candidate picker, ask and poll with progress, claims grouped by label with citations and excerpts, removed-claims note, could-not-be-assessed list, clarify buttons, refusal text, the batch-still-processing notice, history, and suggested questions. A batch question and a single-candidate question both returned cited answers in the browser. | Nothing to build. The picker now also lists files that couldn't be assessed (asking about one returns its reason, labelled Not found in reviewed documents, never a score), and the suggested batch questions include "Who meets both gates?". The long batch search with progress was exercised in F7. Not exercised: clarify and refusal. |
| F6 | Scoring rules page with the evaluation date from the API, no Corrections button anywhere (Export was hidden too until it was built, see above), and `mock-data.ts` removed with no imports left. Accessibility: one keyboard-focus ring for every link, button, disclosure and select (light on the navy sidebar), the ranking table is a focusable region so it scrolls sideways from the keyboard, needs-review reasons are also given as screen-reader text, and the `Dropzone` lint warning is fixed. Long lists: a collapsed claim group renders its items only once opened. Measured on a synthetic batch of 161 rows (renamed copies of the trap PDFs): the ranking filters in about 55 ms, and a 161-item group opens in about 75 to 110 ms with 0 items in the page while closed. | Nothing. The drag-and-drop area itself is mouse-only by design; the two Browse buttons are the keyboard route. |
| F7 | `npx tsc --noEmit`, `npm run lint` (no warnings) and `npm run build` pass. The full run on the 162 sample resumes is done, re-scored with the tightened materials check (V7b), and the two chat checks that the quota had blocked were repeated; see "F7 results" below. | Nothing. The screen recording itself is still to be made. |
| F8 | Root `README.md`: Node requirement, starting the web app next to the API, the six screens, `NEXT_PUBLIC_API_URL`, the frontend checks and the frontend folders. `frontend/README.md`: the create-next-app boilerplate replaced with a short page that points to the root README. `NOTES.md`: the scoring error found in F7 and its fix (V7b), the variation between two fresh AI runs, how AI failures show up, and three more next steps. | Nothing. |

### F7 results (run of 2026-12-19, 162 sample resumes, Gemini free tier, no cache)

| Step | Result |
|---|---|
| 1. Upload all 162 | **Pass.** 161 assessed and 1 listed (`Alelhi Peña.pdf`, image-only) in 995 s. Gemini returned 38 "503 high demand" errors; all were retried and no file failed. Upload, ranking and chat all showed live progress. The files were sent through the API, because the browser automation tool has a 10 MB limit (the folder is 27 MB); the same upload was done in the browser with 3 files in F1. |
| 2. Ranking | **Pass for the rules, differs from the recorded run.** The ranking screen matches the API row for row (161 rows: rank, name, total). Code checks on every row pass: points match ratings, combined AR and totals add up, two decimals, vendor AP has 0 points, both-gates rows first, total descending, shared ranks that skip (… 6, 6, 8 …). `backend/data/ranking_latest.txt` is not in the repo, so no row-for-row comparison with the earlier run was possible. The totals differ slightly from those in `BACKEND_PLAN.md` Phase 8 (Group 1: 19, was 18; invoicing Maybe 38, was 40; AR Yes 47, was 46; payroll Yes 43 / Maybe 9, was 44 / 12; degree Met 62, was 61), and the top of the ranking changed: one candidate now scores 100.00 at rank 1, and Joshua Waddy moved from tied first to Group 2. The cause is that a fresh AI extraction tags some lines differently from the earlier cached one. **After the re-score (see step 3):** the same checks pass on the new batch, invoicing is Yes 2 / Maybe 39 / No 120, and two candidates tie at rank 1 on 67.50. |
| 3. Three candidates against their PDFs | **Quotes pass; one score looks wrong.** For the rank-1 candidate, the top Group 2 candidate and a needs-review candidate, all 130 quotes and literals (names, employers, titles, dates) were found in text extracted from the PDFs independently of the app. Hand-check of the rank-1 candidate (100.00; name left out of this file on purpose): the 65 invoicing points rest on "Researched billing issues and corrected billing errors ( PO’s shipment, billing & shipping addresses, and terms)" at a freight company. That line does not describe preparing or issuing customer invoices for physical products (Rules §1), so by the Rules it is Maybe at most (total 67.50) and arguably No (35.00). The AI tagged it as materials invoicing, and the materials check (ASSUMPTIONS V7) let it through because its product word list accepts "shipment" and "shipping". The gates are also generous: the degree line says "Degree: Accounting & Business Management" without the word bachelor's, and the Excel gate is met by "Record production commissions in Excel Spreadsheets". **Fixed in code (ASSUMPTIONS V7b): shipping words alone no longer count as a product. Re-scored the same day by uploading the 162 files again (13 s, from the cache, no AI calls). Compared row by row with the first run, exactly one candidate changed: invoicing Yes to Maybe, total 100.00 to 67.50, still rank 1 but now tied. No other rating, gate or total moved. The candidate page shows the adjustment "excerpt names no physical product or material".** |
| 4. Chat | **Pass, after a repeat.** First attempt: The invoicing question answered in seconds with the header "Reviewed 162 resumes: 161 assessed, 1 could not be assessed", 3 Documented, 43 Uncertain and 115 Not found, each Documented claim with file, section, page and quote. The SAP search showed progress ("Checking resumes — 5 of 51") and finished in 222 s with 28 Documented (every quote contains "SAP"), but Gemini's free daily quota ran out partway: 22 resumes are marked Uncertain with "the AI check failed (AI daily quota reached)". Those Uncertain claims carry no section. The single-candidate question then failed with "The AI provider's daily quota is used up. Try again later.", shown clearly in the chat. **Repeat on the re-scored batch, in the browser, with a new API key:** the single-candidate question ("What did this candidate do in their current or most recent job, and when?") returned 12 Documented claims in about 20 s, each with file, section and page. The SAP search finished in 101 s with 50 Documented, 1 Uncertain and 110 Not found. Every Documented claim has an excerpt containing "SAP", a section and a page. The one Uncertain claim is the quote check working: the AI's supporting text was not found word for word in the resume, so the claim was downgraded and carries no citation. One Gemini 503 was retried. |
| 5. Trap files | **Pass** (done earlier): unusual text shown, all scores equal, unreadable files listed. |
| 6. Backend stopped | **Failed, then fixed.** Every screen said "No batch yet — Upload resumes" instead of reporting the API. `batch-context.tsx` treated a failed batch-list request as an empty list. Now every data screen shows "Cannot reach the API at …" with a Try again button, and the page recovers on its own, with the same batch selected, when the backend returns. |

## Decisions (proposed, need approval)

| # | Decision | Why |
|---|---|---|
| FD1 | **The browser calls FastAPI directly** (`NEXT_PUBLIC_API_URL`, default `http://127.0.0.1:8000`). The backend already allows `http://localhost:3000` (CORS). There are no Next.js API routes or server-side fetching. | All data is per batch, changes while processing, and lives in the backend. Fetching on the client also avoids Next 16 Cache Components prerender rules for uncached data (`messages/blocking-route.md`). |
| FD2 | **No new dependencies.** Plain `fetch`, plus one small `usePolling` hook. `XMLHttpRequest` only for the upload, to show upload progress. | CLAUDE.md asks before adding dependencies. SWR or TanStack Query would add one for little gain. |
| FD3 | **Current batch** is kept in a React context in the app shell and remembered in `localStorage`. The top-bar batch chip becomes a menu listing `GET /api/batches`. With no batch yet, every screen points to Upload. | It works on every page without `useSearchParams` (which needs Suspense under Cache Components). |
| FD4 | Pages stay server components that render a client "live" view. The candidate route reads its id with `useParams` inside `<Suspense>`. `generateStaticParams` (placeholder ids) is removed. | Follows the Next 16 docs (`messages/next-prerender-client-hook.md`). |
| FD5 | Features not built yet (**Correct a rating**) are hidden until optional Phase 10, not shown as dead buttons. **Export to Excel** was hidden under this rule until it was built on 2026-12-19; it is now on the Ranking screen. The design-preview toggle on Upload ("Processing / Empty / Error") is replaced by the real states. | No UI may suggest something that doesn't happen. |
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
