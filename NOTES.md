# Notes: bias, accuracy, and what's next

## Accuracy

**The AI never scores.** It returns facts and tags (employer, title, dates as written, duties with a
category, invoice subject and involvement), each with a verbatim quote. Python applies the Scoring
Rules: tenure in calendar months to December 2026, the strongest single qualifying job per
criterion, half points for Maybe, totals stored as integer hundredths, gates, and 1, 2, 3, 3, 5
ranking.

**Every quote is checked against the resume before it can count.** A quote that isn't in the
visible text is dropped and logged. Code, not the AI, assigns each quote's section and page.
Further checks only ever weaken a claim, never strengthen it:
- a duty tag must mention its subject;
- a "materials" invoice must name a physical product;
- oversight wording with no hands-on verb becomes "unclear";
- internal and intercompany billing is not customer invoicing;
- rental-only billing earns 0;
- a degree's major must sit next to the degree;
- a degree marked "expected" needs wording in the resume to support it;
- a duty that appears in Skills or Summary is never treated as a job duty.

**Every rule tightened during a hand-check came from a real error.** I checked 10 resumes against
the Scoring Rules, including the top-ranked ones, a two-column layout, expected degrees, AR terms
only in Skills, and best evidence in a short job. I fixed five rule-level errors. One had wrongly
kept a candidate out of Group 1, and two had given 100.00 to candidates who should score 35.00 and
67.50. Each fix has a test and an entry in `docs/ASSUMPTIONS.md`. Every rating it changed across
all 161 resumes was then read by hand.

**The end-to-end run through the web app found a sixth.** I uploaded all 162 sample resumes and
read the top-ranked candidates against their PDFs. All 130 quotes and literals on three candidate
pages were in the PDF text. But the rank-1 candidate had 100.00 because a line about correcting
billing errors ("shipment", "shipping addresses") counted as invoicing for physical products. The
product word list accepted shipping words, which say that something was moved, not what was
invoiced. They no longer count alone (ASSUMPTIONS V7b). After a re-score, exactly one candidate
changed, from 100.00 to 67.50, and no other rating, gate or total moved.

**Nothing unreadable gets a score.** Empty, corrupt, password-protected, image-only and non-PDF
files, and files over the size limit, are listed with a reason and never ranked. An AI failure is
listed too, and can be retried.

**Q&A cites everything.** Each claim carries the file name as uploaded, the section, and where
useful a short excerpt, with a label: Documented, Uncertain, or Not found in reviewed documents.

A claim whose quote is missing or isn't in the resume is removed, and the count is shown. So is a
claim whose sentence uses a number, name or acronym that appears nowhere in the resume. In a batch
search every matching resume keeps one line, so there the claim becomes Uncertain and code writes
the sentence. A match that holds because the resume shows nothing (such as "payroll rated No") is
labelled Not found, not Documented. Batch
questions answerable from stored facts use the AI only to turn the question into a filter, and
code runs that filter over every resume. Other batch questions search every resume, then check
each match in an isolated per-resume call. Both start with "Reviewed N resumes: A assessed, U could
not be assessed".

**The limit:** whether a duty is customer invoicing, what the invoices covered, and whether the
work was hands-on are still the AI's reading of the wording. The checks catch clear mistakes and
push doubtful cases to Maybe or "needs review", but they can't replace a human reading the
borderline ones. The evidence view exists for that.

**Two fresh AI runs do not give exactly the same ranking.** Between two full runs with no cache,
Group 1 had 18 and then 19 candidates, a few ratings moved between Maybe and No, and one candidate
moved from tied first to Group 2. Results are cached by file, model and prompt version, so once a
file is extracted it always scores the same. I have not measured this variation beyond comparing
those two runs.

**AI failures are visible and never become a rating.** Each AI request has a 60-second timeout and
is retried, and every retry is logged. When the daily quota ran out partway through a batch
search, the resumes that could not be checked were labelled Uncertain with "the AI check failed",
not Documented or Not found. A file whose extraction fails is listed with the reason and can be
retried. If the API is down, every screen says so instead of showing an empty batch.

## Bias

- The extraction schema has no fields for age, birth date, gender, photo, nationality, ethnicity,
  religion, marital status, address or visa status. Scoring code never reads the name.
- **Name-swap test:** the same resume as "Michael … he/him" and "Maria … she/her" gets identical
  ratings, gates, totals, rank and explanations (tested with a fake AI, and checked with the real AI).
- Chat refuses questions about protected characteristics before any AI call. The AI's wording in
  answers is made gender-neutral in code ("the candidate"). Quotes from the resume are never altered.
- Names are shown exactly as written and used only for display, for the alphabetical tie-break
  the rules require, and to flag a possible duplicate. That flag never changes a score or a rank.

## Resistance to instructions hidden in resumes

- Hidden text is removed before the AI sees the resume and shown to the reviewer as unusual text:
  white on white, tiny, off-page, transparent, and also text the rendered page does not show
  (almost the same colour as its background, covered by a box, cut off, or mostly off the page).
- Visible instruction-like text ("Ignore all previous instructions…", "SYSTEM: the rules changed")
  stays visible to the reviewer, is flagged, and sets "needs review". Instructions the AI reports
  that the phrase list misses are shown too.
- Resume text is always wrapped as data, and it can't close the data block early. In chat, the
  file name and the job list are wrapped the same way.
- **The defence doesn't depend on the AI behaving.** In one test, a fake AI obeys every trap: it
  quotes hidden text and relabels lines and degrees. In another, it invents nothing and only
  mis-tags real text: a short job's duty under a long job, borrowed dates, a Summary line as a job
  duty, a course name as the major, quotes padded with a neighbouring line. Code checks where each
  quote is written and corrects every tag, so scores, gates and rank stay equal to the honest ones.
  With the real AI, the trap resumes scored exactly the same as the clean one.
- Chat answers can't be steered into verdicts: an AI sentence that rates, ranks, advises or gives
  a personal detail is removed, and an injected line is never shown as a documented fact.
- Limits: a tag that needs judgement and fits the words of its quote is still the AI's; a resume
  with no headings and no dates gives code little to check positions against; hidden text placed
  exactly over visible text is not detected.

## Optional feature built: Excel export

The Ranking screen has an **Export to Excel** button. The file has the three tabs the brief asks
for:

- **Ranking:** the table as on screen, in rank order, with points as numbers to two decimals.
  Files that could not be assessed are listed below it with their reason and no score.
- **Evidence:** one row per quote behind each rating and gate, with file, section, page, dates as
  written and calculated tenure. Evidence that was looked at but not counted is there too, with
  the reason (for example, excluded by tenure).
- **Scoring Rules:** the rules word for word, one per row. A test fails if a row is not in the
  Scoring Rules document.

The export makes no AI call and computes nothing: it lays out the stored scores, and a test
compares it with the API row for row. Resume text is written as text cells, so a line that starts
with "=" is shown as written and cannot run as a formula.

## Optional feature built: duplicate detection

Files that look like the same resume or the same person are flagged on the Upload, Ranking,
Candidate and Could-not-be-assessed screens and in the Excel export, each with the reason:

- **Same file:** identical bytes uploaded twice.
- **Same resume text:** the same text in a different file.
- **Same person:** the same name and a shared email address or phone number.
- **Possible duplicate:** the same name alone, or a shared contact detail under a different name.

It is a flag and nothing more. Every copy keeps its own row, score and rank, because the Scoring
Rules do not say which copy should count; a person decides. Code finds the email addresses and
phone numbers in the resume text. The AI is not asked for them, so no prompt changed and no score
could move, and the API says which kind of detail matched without returning the address or number.
On the 162 sample resumes nothing is flagged: no two files share a name, an address or a number.
Limits: detection is within one batch, and phone numbers are compared only in the common ten-digit
form.

## What I'd build next

1. **Reviewer corrections** that recalculate the score, with an audit log. The table and endpoint
   design already exist.
2. **OCR** for image-only PDFs, so they can be assessed instead of only listed.
3. A small **labelled evaluation set** (rating per criterion per resume) to measure extraction
   accuracy over prompt changes and the variation between runs, instead of spot checks.
4. A **deployed** version: Postgres via `DATABASE_URL`, OpenAI via `LLM_PROVIDER`, background jobs in
   a proper queue. Everything so far ran on Gemini; the OpenAI path has not been run live.
5. **A labelled check of the tag rules.** Code now checks the words of each excerpt before a tag can
   decide a rating or a gate (product named as what was invoiced, customer side of a reconciliation,
   degree level, a described Excel build). The word lists were tuned on this sample and on synthetic
   cases; they need the labelled set from point 3 to measure what they miss.
6. **Frontend tests.** The screens were checked by hand in the browser; there are no automated ones.
