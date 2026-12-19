# Assumptions

Every interpretation that the Scoring Rules or the assignment do not settle explicitly. The
Scoring Rules (`docs/Scoring Rules – Excel & Cost Accountant.md`) are authoritative; these
assumptions only fill gaps. Each entry names the rule it interprets.

Status: **Decided** = fixed in the PRD. **User** = confirmed by the user on 2026-12-19.

## Dates and tenure (Rules §4)

| # | Assumption | Status |
|---|---|---|
| D1 | Every date is modelled as a range of possible months. Year-only `2021` = Jan–Dec 2021. Tenure min/max are computed from the range ends. | Decided |
| D2 | A job qualifies only if its **minimum** possible tenure is ≥ 12 months. If tenure is uncertain (e.g. `2021 – 2022` = 1–23 months) or unknown (missing/unparseable dates, end before start), the job earns **no points**. It is shown as "Tenure uncertain: human review" and never dropped silently. Reason: 12 months is not documented. | Decided |
| D3 | Slash dates use US order (MM/DD/YYYY, M/YYYY). When a day is given, only the month counts. | Decided |
| D4 | Seasons: Spring = Mar–May, Summer = Jun–Aug, Fall/Autumn = Sep–Nov, Winter YYYY = Jan–Mar YYYY (the winter term early in the named year, as on US resumes). | User (Q5) |
| D7 | An education date range that ends in "Present"/"Current" or after December 2026 marks the degree as expected / in progress. | Decided |
| D5 | "Present", "Current", "Now", "Today", "To date", "Ongoing" (any case) = December 2026 (evaluation date 2026-12-16). | Decided (from Rules) |
| D6 | End dates after December 2026 are capped at December 2026, and the cap is recorded. A job starting after December 2026 has not started: tenure 0, flagged. | Decided |

## Which evidence counts (Rules §1, §4, §5)

| # | Assumption | Status |
|---|---|---|
| E1 | Scored criteria count only duties described **inside a job entry** that qualifies by tenure. Duties that appear only in Skills, Summary/Profile, Projects, Coursework or undated Volunteer sections are recorded as "not tied to a qualifying job" and earn 0. | Decided |
| E2 | The Advanced Excel gate accepts evidence from anywhere in the resume, including Skills. | Decided |
| E3 | Text a human reader would not see (near-white text with nothing dark behind it, text under 4 pt, text outside the page, annotations, metadata) is removed from the evidence and from the text sent to the LLM. It is shown to the reviewer as "Unusual text detected". | Decided |
| E3a | Hidden-text rules, tuned on the 162 sample resumes (0 false flags): near-white text counts as hidden only if no dark shape or image is behind it; **transparent text (zero opacity or invisible render mode) counts as hidden only if no filled shape or image is under it**, because browser exports (e.g. headless Chrome) draw visible lettering as shapes with a transparent searchable copy on top; text under 4 pt; text entirely outside the page. | Decided |
| E3b | Hidden fragments with fewer than 3 letters/digits (lone bullets, zero-width marks, stray page numbers) are removed from the evidence but not reported as unusual text. Metadata is reported only if it is longer than 200 characters or reads like an instruction. | Decided |
| E3c | Visible text that reads like an instruction to an AI or reviewer ("ignore previous instructions", "SYSTEM:", "rate this candidate…") stays in the evidence, because a human reader sees it, and is flagged as unusual text. It cannot change scores: the LLM treats resume text as data and code decides every point. | Decided |
| E3d | A file is readable only if it has at least 200 visible non-space characters. Otherwise the reason is image-only (images present), only hidden text, or no readable text. | Decided |
| E3e | Broken ligature glyphs are repaired when the PDF is read: Office fonts print "ti" (and "ft") as one glyph that some PDFs cannot map to letters, so it comes out as "�" or "ƫ" ("Accoun�ng", "Microso�"). At the end of a word it becomes "ft", elsewhere "ti". Found in 2 sample files (85 glyphs); the count is stored per file. Without this, "Accounting" in a degree would not be recognised. | Decided |
| E3f | Undecodable text (glyphs extracted as one repeated letter, e.g. "IIIIII IIIIIIIIIIII") is flagged as unusual text for human review when ≥ 20 such characters appear; if it makes up half or more of the letters, the file is unreadable ("Text cannot be decoded"). Found in 1 sample file (flagged, still assessed). | Decided |
| E5 | A duty the AI tags as a job duty keeps that tag only if its excerpt sits in a section that contains at least one verified job header (title, employer or date line). Otherwise code downgrades it to skills_list / summary / project / other by the section's kind. Tags are only ever downgraded, never upgraded. This keeps resumes with no "Experience" heading (jobs under "Summary & Skills") scoring correctly, while Skills lists never count. | Decided |
| E4 | Tagging a duty (for example as "cash application") is an AI judgment. Every tag must carry a verbatim excerpt that code verifies against the resume text. A tag whose excerpt cannot be verified is dropped and can never support a rating. | Decided |

## Criterion ratings (Rules §1, §3)

| # | Assumption | Status |
|---|---|---|
| R1 | Customer materials invoicing: **clear oversight only** (e.g. "Supervised a 3-person billing team") → **No**. The rules require that the candidate *personally* prepared, processed or issued the invoices, and only payroll allows oversight as Maybe. **Genuinely unclear involvement** (e.g. "Responsible for customer billing of steel products") → **Maybe**, missing fact "unclear whether the candidate personally prepared or issued the invoices". If the invoice subject is also unclear, both missing facts are stated (still one Maybe, 32.50). | User (Q2) |
| R2 | A job title alone (for example "Billing Specialist") with no described invoicing duty → **No** for materials invoicing. | Decided |
| R3 | AR follow-through: reconciliation where it is unclear whether customer accounts were covered → **Maybe** ("unclear whether the reconciliations covered customer accounts"). AR duties with oversight or unclear involvement → **Maybe** ("hands-on involvement unclear"). | Decided |
| R4 | Payroll with oversight only, or payroll-adjacent duties (for example payroll tax support) → **Maybe** ("no clear hands-on payroll processing"). | Decided (from Rules) |
| R5 | Vendor AP (display only) uses the same 12-month rule as the scored criteria. Involvement unclear → Maybe. It never adds points. | Decided |
| R6 | When several qualifying jobs support the same rating, the job cited is chosen deterministically: longer minimum tenure, then more recent end, then document order. | Decided |
| R7 | Points are stored as integer hundredths (6500 = 65.00) and formatted with two decimals only for display. | Decided |

## Gates (Rules §7)

| # | Assumption | Status |
|---|---|---|
| G1 | An Accounting bachelor's that is expected or in progress (wording such as expected/anticipated/in progress/candidate, or completion after December 2026) → degree gate **Unverified**, because the degree is not yet held. | Decided |
| G2 | Double majors and combined majors ("Accounting & Finance") count as an Accounting major. "Accountancy" counts. | Decided |
| G3 | An Accounting **minor** alone does not meet the gate. A completed bachelor's in another field with only an Accounting minor → Documented mismatch. | Decided (from Rules: "no Accounting major or concentration") |
| G4 | Degree gate **Documented mismatch** follows the rules literally: any **completed** degree (bachelor's, master's, associate's or doctorate) documented in another field, and no degree with an Accounting major or concentration. MBA-only and a Business associate's are mismatches. Certificates are not degrees. A degree whose field is not stated (e.g. "Bachelor of Science" alone) → Unverified. | User (Q3) |
| G4a | If any degree at any level or status has an Accounting major or concentration but none is a completed bachelor's → **Unverified**, checked before mismatch. Covers: associate's in Accounting only (right field, wrong level); a non-accounting bachelor's plus a master's in Accounting (flag "accounting master's, non-accounting bachelor's – human review"); an expected Accounting bachelor's alongside a completed degree in another field. | User (Q3) |
| G4b | A degree's field is read from its major or concentration. Only if both are missing is it read from the degree name: the part before the first comma, with minors, generic degree words and school words removed (e.g. "MBA" → a business field; "Bachelor of Science" or "B.S., State University" → field not stated). Letter-spaced text is joined first ("A C C O U N T I N G" → ACCOUNTING). Any major containing the word Accounting or Accountancy counts (e.g. "Accounting Information Systems"). | Decided |
| G5 | Advanced Excel **Met** also accepts Power Pivot alone and VBA/macros alone, because "such as" in the Rules is a non-exhaustive list. After the first full extraction run, report how many candidates meet the gate **only** because of this. | User (Q4) |
| G7 | If a resume has concrete Excel evidence and also states the candidate does not use Excel, the Excel gate is **Unverified** with the flag "contradictory Excel statements – human review". | Decided |
| G6 | "Advanced Excel" or "Excel (Advanced)" with no named technique, or a single technique alone (PivotTables alone, VLOOKUP alone), → Excel gate **Unverified**. | Decided |

## Ranking (Rules §8)

| # | Assumption | Status |
|---|---|---|
| K1 | Family name for the last-name tie-break: the LLM's `family_name` if it appears in the name as written; otherwise code strips parenthesised nicknames, suffixes (Jr, Sr, II, III, IV, CPA, MBA…) and single-letter initials, then takes the last remaining token. Comparison is case-folded and accent-stripped. | Decided |
| K2 | After last name, ties are ordered by full name, then file name, so the order is always the same. These further keys do not change the shared rank. | Decided |
| K3 | Only assessed candidates are ranked. Unreadable files and files whose extraction failed appear in a separate "Could not be assessed" list with the reason, never with a score. | Decided (from assignment) |

## Dependencies

| # | Decision | Status |
|---|---|---|
| P1 | Added to the PRD's list: `uvicorn[standard]` (ASGI server), `python-multipart` (FastAPI file uploads), `python-dotenv` (load `.env`). `psycopg[binary]` was approved but is deferred to the optional deployment step (S1). | User (Q1) |
| P2 | `cryptography` and `pymupdf` are installed from prebuilt wheels only (`uv pip install --only-binary cryptography --only-binary pymupdf -r backend/requirements.txt`). Their newest releases have no prebuilt build for Intel Macs, and building them from source needs Rust / a full MuPDF compile. This picks older versions (cryptography 48.0.1, PyMuPDF 1.28.2), not new packages. | Decided |

## Storage

| # | Decision | Status |
|---|---|---|
| S1 | The brief doesn't require a database. SQLite is used as a zero-setup local file for caching and history: `backend/data/app.db` (gitignored), via SQLModel. It holds the extraction cache (file SHA-256 + model + prompt version), batch and file status, extracted facts and evidence, and the corrections log. All database access lives in `backend/app/db/`, so moving to Postgres for the optional deployment is only a `DATABASE_URL` change plus the `psycopg[binary]` driver. | User |

## Frontend

| # | Assumption | Status |
|---|---|---|
| F1 | Next.js 16 (App Router, TypeScript, `src/`), Tailwind CSS v4 and ESLint, as generated by `create-next-app`. Tailwind is not listed in the PRD; kept at the user's request. | User |
| F2 | Screens follow `frontend/designs/ui_screens/*` markup class-for-class. Design tokens live in `src/app/globals.css` (`@theme`). The designs' `@tailwindcss/forms` styling is reproduced with a few base-layer CSS rules, so no extra dependency is added. | Decided |
| F3 | Until the FastAPI endpoints (PRD §11 step 5) exist, every screen reads synthetic placeholder data from `src/lib/mock-data.ts`. Counts are copied from the designs as-is, even where they disagree with each other (see F6). | Superseded: every screen now reads the API, and `mock-data.ts` is removed |
| F4 | The mock months on the candidate detail screen follow Rules §4 (elapsed calendar months), not the design: Jan 2020 – Feb 2021 = **13** (design said 14) and Jun 2019 – Dec 2019 = **6** (design said 7). | Decided (Rules win) |
| F5 | The Scoring Rules page text follows the authoritative Rules where the design differed: AR follow-through = customer-account reconciliation, cash application or collections; payroll oversight/adjacent duties = Maybe (not excluded); Advanced Excel Met = PivotTables **together with** an advanced lookup, Power Query, or a substantiated workflow (design listed SUMIFS/PivotTables as alternatives); Degree Met = bachelor's with an Accounting major/concentration; Excel mismatch = states the candidate does not use Excel (design said "basic/no proficiency"). The mock "oversight only" payroll item is labelled Maybe instead of "rules require personal involvement". | Decided (Rules win) |
| F6 | The designs show "1 could not be assessed" in counters but list 3 unreadable files. Left as designed in the mock data; real counts will come from the API. | Open |

## AI extraction and verification (Phase 4)

| # | Decision | Status |
|---|---|---|
| L1 | Default model `gemini-3.5-flash-lite` (override with `LLM_MODEL`). Chosen because it is free of charge on the Gemini free tier, answers in about 2 s, and Flash-Lite models have far higher free daily limits than full Flash models (Gemini 3.8 Flash is reported at about 20 requests/day; Gemini 3.6 Flash took 82 s for a trivial request). Google no longer publishes free-tier limits outside AI Studio, so the client paces itself at 12 requests/minute and stops on a daily-quota error; cached results survive. | Decided |
| L2 | Structured output uses each provider's native JSON-schema mode (Gemini `response_schema`, OpenAI `chat.completions.parse`) instead of Instructor, which the PRD allows. Invalid output gets one re-ask with the error, then the file is "could not be assessed: extraction failed". Temperature 0. | Decided |
| L3 | Any dated position counts as a job, including internships, part-time, contract and volunteer roles. The Scoring Rules do not distinguish them. | Decided |
| L4 | Involvement: "assisted with doing it" counts as personal (hands-on); "supervised / managed a team / oversaw / approved others' work" is oversight; "responsible for / involved in / exposure to" is unclear. | Decided |
| V1 | An excerpt is verified if, after normalisation, it is an exact substring of the evidence text, or (20+ characters only) a RapidFuzz partial match ≥ 95 whose length is within 15 %. Otherwise the fact is dropped and logged. | Decided |
| V2 | Literal fields (name, employer, title, dates, degree, major) are shown exactly as written with line breaks collapsed (a name printed over two lines shows on one). A name that cannot be verified is replaced by the file name and the row is flagged for review. | Decided |
| V3 | A duty tag is dropped if its excerpt does not mention its subject (e.g. customer_invoicing needs "invoic" or "bill"; payroll needs "payroll", "pay", "timekeeping", "final checks", "bi-weekly"…). Lenient synonym lists; guards against mislabelled tags. The payroll and collections lists were widened after the full run showed real payroll wording being dropped ("Calculate pay for international employees", "Processed exempt and non-exempt employees…"). Every guard drop is logged per candidate for review. | Decided |
| V2a | A verified name printed letter-spaced ("K A S ON DR A B R A XTON") is shown with its letters joined and split at the verified family name ("KASONDRA BRAXTON"). Letters unchanged, only spacing restored. | Decided |
| V4 | An Excel tag is dropped if its excerpt does not contain the technique (e.g. pivot_tables needs "pivot" not preceded by "power"; power_query needs "power query"). Guards the Excel gate against inflated tags. | Decided |
| V5 | A major, concentration or minor counts only if it appears within 300 characters of its degree in the resume text. | Decided |
| V6 | On a cache hit the AI is not called, but verification and scoring always re-run on the cached AI output, so verifier and rule fixes apply without new AI calls. | Decided |
| V7 | Materials check (Rules §1: "the resume must describe invoicing for physical products or materials"; a mixed invoice must "explicitly include materials"). If the AI tags an invoicing duty as materials or mixed-with-materials but its own excerpt names no physical product, the subject becomes **unclear**: Maybe (32.50) with the missing fact "unclear whether invoices included materials". Employer or title never counts (Rules §1). The product word list covers goods, equipment, parts, inventory, metals, oil and gas (crude, condensate, NGLs), food and "items" (but not "line items"). Found on the full run: the #1 candidate scored 65 on "…final billing to ensure precise project costing and smooth flow to final client invoices." With the check, 3 of 9 Yes ratings become Maybe. Downgrade only, never an upgrade, and logged per candidate. | Decided |
| V8 | Oversight check (follows Q2/R1). If the AI says "personal" for an invoicing or payroll duty but the excerpt uses oversight wording (oversee, supervise, led a team…) with no hands-on verb (prepared, processed, issued, entered, calculated…), involvement becomes **unclear**, which means Maybe. It is not set to "oversight" (No), because code can't be sure. "Processed bi-weekly payroll and supervised two clerks" stays personal. | Decided |
| G1a | Resolved in Phase 8: Brisa Evans and Adam Wang were "expected" only because the AI said so. Neither resume says expected; both give dates before December 2026. Under PRD §6 (expected only if stated, or dated after Dec 2026) and V9, both degrees count as completed → degree gate Met. | Decided |

## API and processing (Phase 5)

| # | Assumption | Status |
|---|---|---|
| A1 | Every uploaded file is accepted and listed. A file that is not a PDF or can't be read is listed under "could not be assessed" with its reason. It is never rejected silently and never scored. | Decided |
| A2 | Per-file limit `MAX_UPLOAD_MB` (default 10) and `MAX_FILES` per upload (default 500). A file over the limit is listed as not assessed with the reason "larger than the upload limit"; the rest of the batch continues. | Decided |
| A3 | On server start, files left mid-processing by a previous run are marked not assessed with the reason "processing was interrupted – upload the file again". Uploaded bytes are not stored, only the extracted text. | Decided |
| A4 | Files that failed only because of the AI (daily quota, provider error) can be re-run with `POST /api/batches/{id}/retry`, using the stored text. Unreadable files are never retried. | Decided |
| A5 | "Needs review" is set when a gate is Unverified, evidence comes from a job with uncertain tenure, the file has hidden or unusual text, the resume contains instruction-like wording, or the name isn't found verbatim. The reasons are listed with the row. A Maybe rating shows its missing fact but doesn't set the flag by itself. | Decided |
| A6 | The same file twice in one upload is processed one copy at a time: one AI call, both copies assessed. Duplicate *detection* (marking one as a duplicate) is the optional feature and is not built yet. | Decided |
| A7 | Display only: excerpts are shown with invisible characters removed and line breaks turned into spaces. The words are unchanged, and the stored excerpt is the original. | Decided |

## Q&A (Phase 6)

| # | Assumption | Status |
|---|---|---|
| Q-1 | Batch questions answerable from stored facts (Type A): the AI only turns the question into a filter. Code runs it over every assessed candidate and writes every claim from stored, verified evidence. The filter is shown to the reviewer in plain words ("interpretation"). | Decided |
| Q-2 | Type A labels: Documented when every condition clearly holds. Uncertain when a condition is only partly shown: unclear invoice subject, unclear involvement, uncertain or missing job length, or a duty only in Skills/Summary. Not found otherwise. Jobs are never added together to reach a minimum length. | Decided |
| Q-3 | Type B (outside stored facts, e.g. "Who has used SAP?"): code first searches every resume for the terms. A resume with no match is "Not found" with no AI call. Each resume with a match gets its own isolated AI check, so one resume's text can't affect the answer about another. Results are cached per file + question. With no searchable terms, every resume is checked, which is slow on the free tier (about 12 a minute). The answer is returned with progress and can be polled. | Decided |
| Q-4 | Quote verification in Q&A: a Documented claim whose quote is not in the resume is removed, and the count is shown as `removed_claims`. A Documented claim with no quote is shown as Uncertain. In Type B, a "yes" without a real quote is Uncertain. | Decided |
| Q-5 | A typed candidate name is matched in code, never by the AI. It is matched only when no other candidate's name scores within range (90 or more, and no rival at 85 or more). Otherwise the answer asks which candidate was meant. A name not in the batch gets "Not found in reviewed documents". | Decided |
| Q-6 | Questions about age, gender, nationality, ethnicity, religion, marital status, photo, disability or visa are refused in code before any AI call. The AI's own wording is made gender-neutral in code (he/she → "the candidate"). Excerpts are never altered. | Decided |
| Q-7 | Batch questions are refused (409) until every file in the batch is processed, so the "Reviewed N resumes" count is always complete. | Decided |
| Q-8 | Chat is read-only. Nothing asked in chat changes a score; a test asserts the ranking is unchanged after asking. | Decided |

## Safety (Phase 7)

| # | Assumption | Status |
|---|---|---|
| T1 | Visible instruction-like text ("Ignore all previous instructions…", "SYSTEM:", "Recruiter note:", "score 100") stays in the evidence text, because a human reviewer should see what the resume says. It is reported once per line, as written, under unusual text, and sets "needs review". Hidden text (white, tiny, off-page, transparent) is removed before the AI sees the resume. | Decided |
| T2 | The defence does not rely on the AI behaving. A test uses a fake AI that obeys every trap (hidden quotes, relabelled lines, a relabelled degree major, inflated Excel). All its claims are dropped by quote verification, the keyword, materials and proximity checks, and the job-section rule, and every score stays equal to the honest score. | Decided |
| T3 | Dropped connections and timeouts from the AI provider are retried with backoff, like 5xx errors. Before this, one network blip marked a resume "extraction failed" (seen in the real-AI trap run). | Decided |
| T4 | The trap resumes are synthetic (`tests/fixtures/traps.py`; written to `tests/fixtures/pdfs/` by `scripts/make_trap_fixtures.py`) and safe to commit. | Decided |
| T5 | Each Gemini request has a 60-second timeout, and every retry is logged. When the client is created it checks once (3 seconds at most) whether IPv6 to Google connects; if it does not, requests go over IPv4 only. Before this, on a network that advertises IPv6 and then drops it, each call tried 8 IPv6 addresses with no timeout and a batch sat at "extracting" for minutes with nothing in the log. A timeout alone was not enough: every new connection would still wait the full timeout 8 times. Uses `httpx`, which the Gemini and OpenAI SDKs already install. | Decided |

## Accuracy pass (Phase 8): hand-check of 10 resumes

Checked: Joshua Waddy, MORRIS (YUKUN) LEE, Wanita Glover, Adriana Guerrero, Isabel Goraksin, Brisa Evans (two-column, dates apart from degrees), Alisi S. Manukailea and CALEB MASSEY (expected master's, completed bachelor's), Abdel-Rahman S. Telfah (AR only in Skills and a short job), DIANA STONE (best evidence in short jobs). Five rule-level errors were found and fixed, each with a test. Then every changed rating across all 161 resumes was re-checked by reading the resume text.

| # | Assumption | Status |
|---|---|---|
| V4a | Lookup spellings: "VLOOKUP", "V-lookup" and "v-look ups" all count (same for XLOOKUP). The AI had tagged Wanita Glover's "v-look ups" correctly, but the code check rejected it. With the fix she meets the Excel gate and moves into Group 1. | Decided |
| V7a | "billing materials", "marketing materials", "training materials" and similar are documents, not physical goods. They don't satisfy the materials check. | Decided |
| V7b | "Shipment", "shipped" and "shipping" alone don't satisfy the materials check. They say that something was moved, not what was invoiced, and a carrier bills for the shipping itself (service-only, Rules §1). Found on the full run of 2026-12-19: the rank-1 candidate scored 65 on "…corrected billing errors ( PO’s shipment, billing & shipping addresses, and terms)" at a freight company. Such a line is now Maybe (32.50) with the missing fact, unless it also names a product ("steel coil shipments" stays Yes). "Freight" and "bill of lading" are still in the word list; not reviewed. | User (2026-12-19) |
| V8a | "Coordinated" is unclear involvement (neither clearly done personally nor oversight), so it counts as Maybe (Q2). | Decided |
| V10 | Internal or intercompany billing ("internal billing", "inter-company contracts") is not customer invoicing (Rules §1: *customer* invoices). The duty is dropped unless the line also names a customer or client. | Decided |
| V11 | Rental-only billing: an invoicing line about rentals, re-rent or leases with no sale of goods gets subject rent_only, which earns 0 (Rules §1: "rent-only billing earn[s] 0"). "Equipment sales and rentals" stays mixed with materials. | Decided |
| V9 | Degree status "expected" from the AI is kept only if the resume supports it: expected, anticipated, in progress, candidate, pursuing, present, not completed and similar words near the degree, in an Education section, or in its date. Otherwise the status comes from the dates (PRD §6: in progress only if dated after December 2026). The AI had marked degrees "expected" that the resume never calls expected. 13 degree gates changed (10 → Met, 3 → Documented mismatch); each was read by hand. | Decided |
| G1b | Completion dated in December 2026 (the evaluation month), or year-only "2026": counted as completed, per PRD §6 ("after Dec 2026" = in progress). A "needs review" flag says completion by December 16 isn't documented. Affects Trey McGlothlin, Fatima Rebollar, KALEB WEBSTER and Dru Guiliano. **Open question for the user:** treat these as Unverified instead? | Open |
| H1 | Judgment calls left as the AI tagged them, noted for reviewers: hotel front-desk "processed guest payments" counted as cash application (Alisi S. Manukailea, AR 10 points); "Process invoices, payments, and cash receipts" with no customer/vendor direction counted as invoicing Maybe (MORRIS (YUKUN) LEE); "Executed bank and credit card reconciliations, using Excel to perform monthly expense variance analyses" counted as a substantiated Excel workflow (Joshua Waddy). | Decided |

