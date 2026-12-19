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

**Nothing unreadable gets a score.** Empty, corrupt, password-protected, image-only and non-PDF
files, and files over the size limit, are listed with a reason and never ranked. An AI failure is
listed too, and can be retried.

**Q&A cites everything.** Each claim carries the file name as uploaded, the section, and where
useful a short excerpt, with a label: Documented, Uncertain, or Not found in reviewed documents.

A Documented claim whose quote isn't in the resume is removed, and the count is shown. Batch
questions answerable from stored facts use the AI only to turn the question into a filter, and
code runs that filter over every resume. Other batch questions search every resume, then check
each match in an isolated per-resume call. Both start with "Reviewed N resumes: A assessed, U could
not be assessed".

**The limit:** whether a duty is customer invoicing, what the invoices covered, and whether the
work was hands-on are still the AI's reading of the wording. The checks catch clear mistakes and
push doubtful cases to Maybe or "needs review", but they can't replace a human reading the
borderline ones. The evidence view exists for that.

## Bias

- The extraction schema has no fields for age, birth date, gender, photo, nationality, ethnicity,
  religion, marital status, address or visa status. Scoring code never reads the name.
- **Name-swap test:** the same resume as "Michael … he/him" and "Maria … she/her" gets identical
  ratings, gates, totals, rank and explanations (tested with a fake AI, and checked with the real AI).
- Chat refuses questions about protected characteristics before any AI call. The AI's wording in
  answers is made gender-neutral in code ("the candidate"). Quotes from the resume are never altered.
- Names are shown exactly as written and used only for display and for the alphabetical tie-break
  the rules require.

## Resistance to instructions hidden in resumes

- Hidden text (white on white, tiny, off-page, transparent) is removed before the AI sees the
  resume and shown to the reviewer as unusual text.
- Visible instruction-like text ("Ignore all previous instructions…", "SYSTEM: the rules changed")
  stays visible to the reviewer, is flagged, and sets "needs review".
- Resume text is always wrapped as data, and it can't close the data block early.
- **The defence doesn't depend on the AI behaving.** In a test, a fake AI obeys every trap. It
  quotes hidden text and relabels lines and degrees. Code drops every one of those claims, and all
  scores stay equal to the honest score. With the real AI, the trap resumes scored exactly the same
  as the clean one.

## What I'd build next

1. **Reviewer corrections** that recalculate the score, with an audit log. The table and endpoint
   design already exist.
2. **Excel export** with Ranking, Evidence and Scoring Rules tabs.
3. **Duplicate detection:** the same file twice (same hash), and the same person in two files
   (name plus contact details).
4. **OCR** for image-only PDFs, so they can be assessed instead of only listed.
5. A small **labelled evaluation set** (rating per criterion per resume) to measure extraction
   accuracy over prompt changes, instead of spot checks.
6. A **deployed** version: Postgres via `DATABASE_URL`, OpenAI via `LLM_PROVIDER`, background jobs in
   a proper queue.
