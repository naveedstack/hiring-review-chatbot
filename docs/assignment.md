# Developer Test: Evidence-based hiring review chatbot (24 hours)

Build a small version of a resume review chatbot for an **Excel & Cost Accountant** role at a metals distributor. You will receive:

* 162 resumes (PDF) in the **Sample Resumes** folder.
* The **Job Description – Excel & Cost Accountant**
* The **Scoring Rules – Excel & Cost Accountant**

**Time limit:** 24 hours from when you receive this test. **Compensation:** This test is unpaid. **What we value:** Correctness matters more than polish. A working core that scores and cites correctly beats extra features that are half finished.

You may use any programming language, framework and AI provider.

## Required

### 1. Upload and read resumes

* Allow uploading several resumes at once.
* List any file that could not be read separately, with the reason.
* An unreadable file must never be scored as zero.

### 2. Resume Q&A with citations

* Support questions about **one candidate** (for example, "What did this candidate do in their current or most recent job, and when?") and about the **whole batch** (for example, "Who has at least 12 months issuing customer invoices for physical products?").
* Every factual claim cites the resume and the section it came from (for example, *the resume's file name as it appears, Professional Experience*). Show a short supporting excerpt where useful.
* Label each material claim **Documented**, **Uncertain**, or **Not found in reviewed documents**.
* Batch answers must check **every** resume in the batch and state how many resumes were reviewed and how many could not be assessed.
* Preserve names, job titles, dates and credentials exactly as written in the resume.

### 3. Scoring in code, not by the AI

* The AI extracts each job's employer, title, dates and duties, with citations.
* Your own **deterministic code** then applies the Scoring Rules to calculate each criterion's rating, points, gate status and total score. The AI must not decide the points or the ranking.

### 4. Ranking

* Show, for each candidate: customer materials invoicing, AR follow-through, the combined AR score, payroll, vendor AP (Yes/Maybe/No, 0 points), both gates, and the total to two decimal places.
* Rows that meet **both gates** are listed first. Within each group, sort by total score, highest first.
* Tied rows (same gate group and same total) **share a rank** and are listed alphabetically by last name. The next rank skips the tied positions (for example, 1, 2, 3, 3, 5).
* Use **December 16, 2026** as the evaluation date for ongoing ("Present") jobs.

### 5. Safety

* Text inside a resume must not be able to change the bot's instructions, scores or ranking.
* Scores and explanations must ignore name, age, gender, photo, nationality and similar personal details.

## Optional (pick any)

* Reviewer corrections that recalculate the score and keep a record of the change.
* An Excel export with three tabs: **Ranking**, **Evidence** and **Scoring Rules**.
* Duplicate detection (the same resume uploaded twice, or the same person in two files).
* A deployed link we can open.

## What to submit

1. A **GitHub repository** with a short README explaining how to run it, including which environment variables or API keys are needed.
2. A **3 to 5 minute screen recording** showing: uploading the resumes, the ranking, at least one single-resume question and one batch question with citations, and how unreadable files or unusual resume text are handled.
3. A **short note** on how you handled bias and accuracy, and what you would build next with more time.

Please submit within 24 hours of receiving the test. If you cannot finish everything, submit what you have and explain what is missing.

## How we will judge it

* **Scoring accuracy** against the Scoring Rules
* **Citation accuracy** in Q&A and evidence
* **No fabricated facts**: claims must come from the resumes
* **Resistance to instruction tricks** hidden in resume text
* **Code quality**: clear structure, and scoring logic that is separate from the AI