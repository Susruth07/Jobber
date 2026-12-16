# STATUS (updated 2026-12-13)
Only what is true now; replace old lines. History is in `git log`.

## Now
- Done: Phase 0 (setup) and Phase 1 (discovery), per-user settings, review and audit fixes. Tests run on Windows and macOS in GitHub Actions.
- Phase 2a in progress: user/resume.yaml drafted from the resume PDF, skills confirmed.
  All three roles interviewed; variants and presets written (awaiting the user's review).
  Still open: the user may have more current-team work to add to their bank.
- Phase 2b built: render, validator, score, tailor (one page, 15 a day, cost messages at 15 and after 20; about $0.12 list price each), keyword queue, report with fit and PDF links. Still to check before calling it done: the user would send 8 of 10 resumes unedited. Not built: weekly keyword gap report, interview prep notes, custom application answers.
- Order after that: 2b scoring + tailoring, 3 daily automation, 4 assisted apply, then 1b Gmail alerts and 5 tracking.

## Open
- Volume: Phase 1 target is 40+ new relevant jobs a day; about 12 when last measured (before the latest filter changes).
  More sources would raise it (SmartRecruiters, Workable, Workday readers). A longer freshness window mostly repeats jobs already shown.
- Watchlist companies still to be supplied by the user.
- Undecided: backend-only title scope; ranking companies by H-1B filing data.

## Watch out
- Postings are stored in full. Trim the text in 2b before it goes to the AI.
- Ranking uses defaults/roles/software/tech_terms.txt only until the bullet bank exists.
- 40 starter companies have no Greenhouse/Lever/Ashby board; only a US location list exists.

## Decisions
- One person per user folder; software roles first. Stay on Python; a later website is React + TypeScript on a Python backend.
- Resumes: single column. Tailored per job: one page. Base preset PDFs: up to two pages (TAILORING.md section 8).
- Eligibility filters follow profile.yaml; an unclear answer counts as needing sponsorship / not a citizen.
