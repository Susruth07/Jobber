# Jobber

Personal daily job-discovery, resume-tailoring and assisted-apply tool (Windows, plain Python + SQLite).
Read STATUS.md first. PLAN.md and TAILORING.md are the full spec: read only the sections the current task needs.

**Do not start a phase until the user says so.**

At each checkpoint (phase step done, before a commit), update STATUS.md in the same commit. Keep it under 30 lines: replace, don't append.

## Hard rules
- Never click a final Submit button automatically. Scripts pre-fill; the user submits.
- Never automate LinkedIn, Indeed or Glassdoor logins, Easy Apply or page scraping.
- Resume content follows the claims policy in TAILORING.md section 5. Titles and dates are never altered; no hidden text.
- Work authorization, sponsorship, relocation, salary, start date and EEO answers come from user/profile.yaml only, never from an LLM.
- Polite fetching: at most 1 request/second per host, real User-Agent, cache responses.
- Never commit or print: .env or anything in user/ (both gitignored). Do not put personal data in code, tests or docs.
- Keep it simple: plain Python, SQLite, no web framework, no Docker.

## How to run (PowerShell, from the repo folder)
    uv run pytest -q                      # must pass after every change
    uv run jobber init                    # first-time setup questions
    uv run jobber doctor                  # what is set up, what is missing
    uv run jobber discover              # find job boards for defaults/seed_companies.yaml
    uv run jobber discover --retry-missing
    uv run jobber daily                 # collect + filter + report + companies page
    uv run jobber collect | filter | report | companies | stats
    uv run jobber score [--limit N]       # AI reads filtered jobs: fit + requirements (output/<date>/scored.json)
    uv run jobber tailor [--limit N] [--force]   # AI tailors a resume PDF per scored job
    uv run jobber keywords [apply]       # skills to confirm (state/keyword_queue.yaml), then remake PDFs
    uv run jobber render --preset backend   # resume PDF from a preset in resume.yaml
    uv run jobber watchlist add "Company"   # priority company
Outputs: user\output\<date>\index.html (jobs), user\output\companies.html (found / not found), user\output\<date>\filtered.json.
`--user DIR` (or JOBBER_USER_DIR) runs everything against another person's folder; examples/ is a made-up one.
Machine setup: Python/uv/Chromium live in C:\Users\<you>\.jobber-tools (the Claude desktop app redirects AppData writes). .env holds PLAYWRIGHT_BROWSERS_PATH and CLAUDE_CLI_PATH; the package loads it on import.

## Code map (src/jobber/)
config.py, http.py (polite client + cache), models.py (Job, dedup key), db.py (SQLite schema/upsert),
sources/{greenhouse,lever,ashby}.py (one module per job-board service: parse, fetch, probe),
collect.py, filter.py (funnel, watchlist, keyword pre-score), report.py + ui.py (HTML), companies.py,
discover.py (company name to board), render.py (resume HTML + PDF + checks), validate.py (rules a selection must pass), llm.py (Claude program call, JSON, usage log), score.py (fit + requirements), tailor.py (per-job selection and PDF), keywords.py (queue of unconfirmed skills), watchlist.py, search.py, onboarding.py (init, doctor), cli.py.
Modules, templates and packages for later phases are not in the repo yet: add each when its phase is built (PLAN.md has the layout).
Files: defaults/ is shared and committed (settings, dealbreaker wording, locations, role keyword lists, starter companies).
user/ is one person's and gitignored (profile, search, resume, watchlist, companies, state, output).
Never hardcode anything that differs between people; read it from the user folder.

## Conventions
- Each job-board service is a module exposing fetch(client, slug, company) -> list[Job] | None and probe(client, slug). Add new sources the same way and register them in sources/__init__.py.
- Titles and locations are plain words in search.yaml (patterns built in search.py); dealbreaker regexes live in defaults/dealbreakers.yaml. Add a test for every new pattern.
- Tests use fixtures in tests/fixtures and a FakeClient (tests/conftest.py); never hit the network in tests.
- Use pathlib everywhere, UTF-8, set PYTHONUTF8=1. Pass prompts to the claude CLI through stdin (Windows command-line limit).

## Agent skills

### Issue tracker

Issues and specs are local markdown files under `.scratch/` (gitignored). See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels, unchanged. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
