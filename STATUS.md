# STATUS (updated 2026-12-12)
## Where we are
- Phase 0 (setup): done. Git, uv, Python 3.12, Playwright Chromium and packages installed; repo initialized (remote: github.com/Susruth07/Jobber).
- Phase 1 (discovery): built and tested on the user's PC. Collectors for Greenhouse, Lever and Ashby, SQLite with dedup, filter funnel, HTML report, companies page, watchlist.
- Phase 1b (Gmail alerts + discover from alert emails), 2a (bullet bank), 2b (scoring + tailoring), 3 (daily automation), 4 (assisted apply), 5 (tracking): not started.
- The Phase 1 acceptance check (40+ relevant new jobs per day on 2 consecutive days) is NOT met yet: about 12 roles/day.

## What is built
- Settings are separated from code: defaults/ (shared), user/ (personal, gitignored), examples/ (made-up person). `jobber init` and `jobber doctor`.
- 203 seed companies (defaults/seed_companies.yaml): 163 have a readable board (about 100 Greenhouse, 14 Lever, 50 Ashby); 40 not found.
- Collect: 156+ boards, about 25,600 open postings; second run adds 0 duplicates (cross-source dedup on company+title+location, URL dedup).
- Filter funnel (user/search.yaml): fresh (48h) > title > full-time > location > no-dealbreaker phrases > company cap > top N. Latest run: 25,602 > 595 > 55 > 55 > 38 > 22 > 22 > 22.
- Report: output/<date>/index.html with plain-English funnel bars, source cards, roles grouped across cities, watchlist stars. output/companies.html lists every seed company found / not found.
- Watchlist: user/watchlist.yaml (empty until the user supplies companies): always collected, exempt from the per-company cap and the top-N cut, highlighted.
- 24 tests pass (uv run pytest -q).

## Decisions made
- One person per user folder. Software roles first; keyword and verb lists are per role pack so others can be added.
- Stay on Python. A website later would be a React app in TypeScript on a Python backend.
- Sponsorship and citizenship filtering follow the answers in profile.yaml; an unanswered question counts as needing sponsorship / not a citizen.
- Only a US location list exists so far (defaults/locations/us.yaml).

## Known issues
- Postings are stored in full (the filter must see every line). Trim the text when scoring is built, before it goes to the AI.
- Volume is low mainly because of the 48-hour freshness window (595 of 25,600 postings qualify).
- 40 seed companies have no Greenhouse/Lever/Ashby board (Netflix, Tesla, Atlassian, CrowdStrike use own sites or Workday; others unknown).
- HubSpot board found (51 jobs) may be partial. Asure board has a junk TEST posting.
- Greenhouse does not report employment type, so full-time is assumed unless the description says otherwise.
- Prescore currently counts tech_terms only (resume.yaml is empty until Phase 2a); ranking will improve after the bullet bank exists.
- A Frontend-only role can pass (title filter is not backend-specific). Add a title exclude if the user wants backend only.
- The seed list was chosen by Claude from general knowledge, not checked against visa-sponsorship data.

## Open questions for the user
1. Widen freshness from 48h to 7 days (recommended; biggest lever on volume)?
2. Must-watch company list for the watchlist (user will provide).
3. Cross-check seed companies against US Department of Labor H-1B filings to rank sponsor-friendly employers?
4. Cover companies with their own career sites: (a) SmartRecruiters and Workable readers (about 1 evening each), (b) Workday per-company reader (1-2 evenings, unofficial endpoint, can break), (c) browser-based reader for single sites (slowest, fragile). Also Oracle/other systems. Never LinkedIn/Indeed/Glassdoor.
5. Backend-only title scope?
6. Go/no-go on moving to Phase 1b (Gmail alerts) or Phase 2a (bullet bank) next.

## Product idea (not started)
Turn Jobber into a reusable product for other job seekers: a core engine (collect, filter, score, tailor, report), source plugins (one module per job-board service, same fetch/probe contract), LLM backend plugins (claude_cli, api, session), and per-user config (profile, filters, seed list, watchlist, resume bank) kept separate from code. Keep every personal value out of code so this stays possible. Do not build any of it until asked.
