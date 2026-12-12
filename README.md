# Jobber

A personal job-search tool that runs on your own computer (Windows or macOS). It reads public company job boards, filters the postings against your search and gives you a short list to apply to. It never submits an application for you.

## What works today
- Collects postings from company job boards on Greenhouse, Lever and Ashby, without duplicates.
- Filters them by age, job title, job type, location, dealbreaker wording and a per-company limit.
- Writes an HTML report, a list of the companies searched, and highlights your watchlist.

Not built yet: email job alerts, scoring, resume tailoring, scheduling, assisted apply and application tracking.

## Setup
You need Git and [uv](https://docs.astral.sh/uv/). Install them once:

- **Windows** (PowerShell): `winget install Git.Git astral-sh.uv`
- **macOS** (Terminal, with [Homebrew](https://brew.sh)): `brew install git uv`

Then, in a new terminal window, on either system:

```sh
git clone https://github.com/Susruth07/Jobber.git
cd Jobber
uv sync
uv run jobber init      # asks about you and your search
uv run jobber doctor    # says what is missing
uv run jobber daily     # collect, filter and report
```

Then open `user/output/<date>/index.html` (on a Mac: `open user/output/<date>/index.html`).

Paths below are written Windows-style; on a Mac use `/` in place of `\`. A Mac needs no `.env` file for the current features.

## Your settings
Everything about you is in the `user\` folder. Git ignores it, so it is never published.

| File | What it holds |
|---|---|
| `profile.yaml` | contact details and fixed answers: work authorization, sponsorship, citizenship, EEO |
| `search.yaml` | job titles wanted and excluded, locations, job types, dealbreakers, limits |
| `watchlist.yaml` | companies you care most about |
| `companies.yaml` | job boards to read, once you add to the starter list |
| `resume.yaml` | your experience, for the tailoring stage that isn't built yet |
| `settings.yaml` | optional overrides of `defaults\settings.yaml` |

`state\` (the job database and cache) and `output\` (reports) are created there too.

`require_sponsorship` and `us_citizen` in `profile.yaml` decide which postings are dropped. A blank answer counts as needing sponsorship and not being a citizen.

## Commands
| Command | Does |
|---|---|
| `uv run jobber daily` | collect, filter and write the reports |
| `uv run jobber collect` / `filter` / `report` / `companies` / `stats` | one step at a time |
| `uv run jobber discover "Company"` | find a company's job board |
| `uv run jobber watchlist add "Company"` | prioritize a company |
| `uv run jobber --user <folder> <command>` | use another person's folder |

`examples\` holds a made-up person. To try it: `uv run jobber --user examples daily`. Each folder has its own job database, so this collects the jobs first.

## Limits
- Only US locations are supported.
- The setup questions and keyword lists are for software roles.
- Companies that use other hiring systems are not covered.

## Rules the tool keeps
- You click Submit, always.
- No automated LinkedIn, Indeed or Glassdoor logins or page scraping.
- At most one request per second to each job board host.
- Titles and dates on a resume are never altered.
- Legal and EEO answers come from your profile, never from an AI.

## Development
`uv run pytest -q`. The full plan is in `PLAN.md` and `TAILORING.md`; current progress is in `STATUS.md`.

Shared files live in `defaults\`. To support another country, add `defaults\locations\<code>.yaml`.
