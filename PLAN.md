# Jobber — Daily Job Discovery, Resume Tailoring & Assisted Apply (Windows)

> Instructions for Claude (Claude desktop app → **Code** tab, on Windows).
> Read this file and **TAILORING.md** fully before writing code.
> Build phase by phase. Each phase ends with a demo on 5 real jobs and a go/no-go check with me.
> Do not start the next phase until I say so.

## 0. Goal
Every morning, automatically:
1. Find **new (last 24–48h) full-time Software Engineer / Senior Software Engineer** postings.
2. Filter and rank them by fit to my profile.
3. Generate a **tailored resume PDF** for the top 40–50 (rules in TAILORING.md), plus answers to common application questions.
4. Open **pre-filled application tabs** (Greenhouse / Lever / Ashby). I review each one and click Submit myself.
5. Track everything: found → tailored → opened → applied → response.

## 1. Hard rules
- **Never click the final Submit button automatically.** Scripts pre-fill; I submit.
- **Never automate LinkedIn, Indeed or Glassdoor logins, Easy Apply, or page scraping.** Use their job-alert *emails* only.
- **Resume content follows the claims policy in TAILORING.md §5.** Titles and dates are never altered; no hidden or white-text keywords.
- **Deterministic answers only** for work authorization, sponsorship, relocation, salary, start date and EEO questions. They come from `user/profile.yaml`, never from the LLM.
- **At most 2 applications per company per 30 days** (configurable).
- Polite fetching: at most 1 request/second per host, a real User-Agent, cache responses.
- **No secrets or personal data in git:** `.env`, `user/profile.yaml`, `state/` and `output/` are gitignored.
- Keep it simple: plain Python scripts, SQLite, no web framework, no Docker.

## 2. Architecture
```
 06:30  Windows Task Scheduler → scripts\run_daily.ps1
        │
        ├─ [1] collect   ATS JSON feeds (Greenhouse/Lever/Ashby) + Gmail job-alert emails (+ optional JSearch API)
        │                → SQLite `jobs` (dedup on normalized company+title+location and on URL)
        ├─ [2] filter    title/seniority/location/freshness/keyword pre-score            (no LLM)
        ├─ [3] score     LLM, batches of 10 trimmed JDs → fit + requirements JSON         (cheap model)
        ├─ [4] tailor    LLM selects/adapts from the bullet bank → validator → PDF        (TAILORING.md)
        │                + proposes new keywords → state/keyword_queue.yaml
        └─ [5] report    output\YYYY-MM-DD\index.html  (ranked table, coverage, PDFs, keyword queue)

 ~07:30 (me)  answer the keyword queue → `jobber keywords apply` (re-renders affected PDFs, no LLM)
              `jobber apply --batch 10` → pre-filled tabs → I review and Submit
```

## 3. Tech stack (Windows 11)
| Need | Choice |
|---|---|
| Building / maintaining the code | Claude desktop app → **Code** tab, opened on the `Jobber` folder |
| Python env | `uv` (`winget install astral-sh.uv`), Python 3.12 |
| Git | Git for Windows (`winget install Git.Git`); the Code tab may require it |
| HTTP | `httpx` |
| Data | SQLite (`sqlite3` stdlib), `pydantic` for schemas, `PyYAML` |
| Resume PDF | Jinja2 HTML template → Playwright `page.pdf()` (layout spec: TAILORING.md §8) |
| Browser pre-fill | Playwright (Python), `launch_persistent_context` with profile dir `state/chrome-profile`, `channel="chrome"` |
| Email alerts | Gmail API, OAuth "Desktop app" client, scope `gmail.readonly` |
| Scheduling | Windows Task Scheduler (`Register-ScheduledTask`) |
| LLM | Pluggable backend, see §7 |

**Windows gotchas to handle:**
- Use `pathlib` everywhere. Set `PYTHONUTF8=1` in `run_daily.ps1`.
- Find the CLI with `shutil.which("claude")` (it may be `claude.exe` or `claude.cmd`).
- **Pass prompts through stdin**, not as arguments. The Windows command line is limited to about 32k characters.
- Task Scheduler: "Run only when user is logged on", plus `-StartWhenAvailable` so a missed 06:30 run happens when the laptop wakes.

## 4. Repo layout
> Since 2026-12: shared files are in `defaults/`, one person's files (including `state/` and `output/`) are in the gitignored `user/` folder, and `config.yaml` is split into `user/search.yaml` and `defaults/settings.yaml`. See CLAUDE.md. The tree below is the original plan.
```
Jobber/
  PLAN.md  TAILORING.md
  CLAUDE.md               ← short: "Follow PLAN.md + TAILORING.md. Current phase: N."
  pyproject.toml  .env.example  .gitignore
  data/
    profile.yaml          ← personal info + deterministic answers (gitignored)
    resume.yaml           ← bullet bank (schema: TAILORING.md §2)
    tech_terms.txt        ← dictionary of tech terms for keyword detection/validation
    verbs.txt             ← approved past-tense action verbs, tagged led/built/contributed (TAILORING §7, §9)
    companies.yaml        ← ATS watchlist (auto-grows)
    config.yaml           ← filters, limits, models, schedule
  prompts/  score.md  tailor.md
  templates/  resume.html.j2  resume.css
  src/jobber/
    cli.py                ← collect|filter|score|tailor|render|report|daily|apply|mark|retailor|keywords (apply|gaps)
    db.py
    sources/{greenhouse,lever,ashby,gmail_alerts,jsearch}.py
    discover.py           ← company name → ATS slug detection
    jd_clean.py           ← HTML→text, strip EEO/benefits boilerplate, cap ~1,200 words
    filter.py  llm.py  score.py  tailor.py  validate.py  keywords.py  render.py  report.py
    prefill/{common,greenhouse,lever,ashby}.py
  scripts/  run_daily.ps1  register_task.ps1
  tests/                  ← fixtures: saved ATS JSON, sample alert emails, sample bank
  state/                  ← gitignored: jobs.db, keyword_queue.yaml, llm_log.csv, logs/, chrome-profile/
  output/YYYY-MM-DD/      ← gitignored: index.html, resumes/<job_id>/*.pdf, selections/*.json, interview_prep/*.md
```

## 5. Data files

### user/profile.yaml (gitignored)
```yaml
name: "First Last"
email: "me@example.com"
phone: "+1-555-555-5555"
location: "City, ST"
linkedin: "https://linkedin.com/in/..."
github: "https://github.com/..."
answers:                      # deterministic, never LLM-generated
  authorized_to_work_us: "Yes"
  require_sponsorship: "No"     # FILL IN
  willing_to_relocate: "Yes"
  remote_preference: "Remote or Hybrid"
  earliest_start: "2 weeks"
  salary_expectation: "Open / market rate"
  eeo_gender: "Decline to self-identify"
  eeo_race: "Decline to self-identify"
  eeo_veteran: "I don't wish to answer"
  eeo_disability: "I don't wish to answer"
```

### user/resume.yaml
See **TAILORING.md §2**.

### data/config.yaml
```yaml
titles_include: ['(?i)\b(senior\s+)?software\s+(engineer|developer)\b', '(?i)\bSWE\b', '(?i)\b(backend|full[- ]?stack|platform)\s+engineer\b']
titles_exclude: ['(?i)\b(intern|internship|contract|contractor|part[- ]time|staff|principal|manager|director|qa|sdet)\b']
locations_include: ['(?i)remote', '(?i)united states']   # FILL IN
exclude_phrases: ['(?i)security clearance']               # adjust (e.g. "no sponsorship" if relevant)
max_age_hours: 48
per_company_cap_30d: 2
daily_target: 50
score_top_n: 80
min_fit: 65
llm:
  backend: claude_cli        # claude_cli | api | session   (see §7)
  score_model: haiku         # api: claude-haiku-5-5
  tailor_model: sonnet       # api: claude-sonnet-5-5
  use_batch_api: true        # api backend only, 50% cheaper
```

## 6. Pipeline specs

### [1] collect
- **Greenhouse:** `GET https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`. Per-job questions: `GET .../jobs/{id}?questions=true`.
- **Lever:** `GET https://api.lever.co/v0/postings/{company}?mode=json`. Apply URL: `https://jobs.lever.co/{company}/{id}/apply`.
- **Ashby:** `GET https://api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true`.
- **Gmail alerts:** query like `newer_than:2d (from:jobalerts-noreply@linkedin.com OR from:indeed)`. **Verify the actual sender addresses from my inbox.** Extract company, title, location and link. **Do not fetch LinkedIn pages.** Run `discover.py` to find the same job on the company's ATS and use that JD and apply link. If not found, list it under "Manual (LinkedIn link)" in the report.
- **discover.py:** given a company name, try likely slugs against the three ATS endpoints. On a hit, add the company to `companies.yaml`. Also harvest slugs from any `greenhouse.io`, `lever.co` or `ashbyhq.com` URL seen anywhere.
- **Seed list:** I provide 100–300 target companies; help me find their ATS slugs.
- **Optional:** JSearch (RapidAPI) behind a config flag.
- "New" means `first_seen_at` within the window.
- **Acceptance:** safe to re-run, 0 duplicates on a second run, prints a count per source.

### [2] filter (no LLM)
- Apply title include/exclude, location, freshness, exclude phrases and the per-company cap.
- Keyword pre-score = weighted overlap between the JD and the bank's skills **plus `tech_terms.txt`**, so jobs heavy in keywords I haven't listed yet aren't dropped. Keep the top `score_top_n`.
- **Acceptance:** prints counts at each filter step.

### [3] score (LLM, cheap model)
- Input: my 1-paragraph profile (fixed prefix, cacheable) plus 10 trimmed JDs per call.
- Output per job: fit, level, blockers, reason **plus requirements extraction** (schema in TAILORING.md §3).
- Blockers include: `years_required` more than 2 above my computed years, a required clearance, a sponsorship conflict with `profile.yaml`, or onsite in a location I excluded.
- Keep `fit >= min_fit`, sort, take the top `daily_target`.
- **Acceptance:** malformed JSON → 1 retry → skip and log. 80 jobs in under 3 minutes.

### [4] tailor
Everything is in **TAILORING.md**: rules §4, claims policy §5, keyword loop §6, validator §7, layout §8, prompt §12.

### [5] report
- `output/YYYY-MM-DD/index.html`, one row per job:
  - rank, company, title, location, fit, ATS, job link, PDF link
  - coverage table, gaps, validator warnings, diff against preset
- Sections at the top:
  - **Keyword queue:** new keywords seen today, with counts and example jobs (TAILORING.md §6)
  - **Manual:** Workday, LinkedIn-only and unknown-ATS jobs, with links and PDFs ready

### [6] apply (assisted, on demand)
- `jobber apply --batch 10` opens the next 10 "tailored" jobs in tabs.
- Per ATS:
  - fill contact fields and upload the PDF
  - fill deterministic answers from `profile.yaml` and custom answers from the tailor output
  - leave anything unrecognized blank and **highlight it** with injected CSS
- **Do not submit.** Navigation to a confirmation page → mark `applied`. A tab closed without confirmation → `skipped`. `jobber mark <id> applied` is the manual fallback.
- Use the direct ATS application URL, not the company's embedded career page.
- **Acceptance:** on 10 real Greenhouse/Lever/Ashby jobs, most standard fields fill correctly; nothing is submitted automatically.

## 7. LLM backend (`llm.py`)
```python
def complete_json(prompt: str, schema: type[BaseModel], model: str) -> BaseModel: ...
```
- **claude_cli** (default while on Max/Pro):
  - The Claude Code command-line program, installed once so Task Scheduler can call it. I never need to use it directly.
  - Call: `subprocess.run([which("claude"), "-p", "--output-format", "json", "--model", model], input=prompt, text=True, encoding="utf-8", capture_output=True, timeout=300)`.
  - Parse the envelope's `result`, extract the JSON, validate with pydantic, retry once.
  - Run with no tools (check `claude --help` for current flags).
  - On a usage-limit error, stop gracefully and keep finished work; the next run resumes.
- **api:**
  - official `anthropic` Python SDK, key read from `.env`
  - structured outputs (`client.messages.parse` with the pydantic model)
  - prompt caching on the fixed prefix (profile / bullet bank)
  - optional Message Batches for 50% off
  - models `claude-haiku-5-5` (score) and `claude-sonnet-5-5` (tailor), low or medium effort
- **session** (fallback, no CLI and no API):
  - The 06:30 run does collect + filter only and writes `output/<date>/to_score.json`.
  - I open the Claude app and say "run today's scoring and tailoring". Claude reads the inputs, writes `scored.json` and `selections/*.json` following the same schemas, then runs `jobber render` and `jobber report`.
- Log tokens and duration per call to `state/llm_log.csv`.

## 8. Budget (estimates; replace with real numbers from llm_log.csv)
| Step | Calls/day | Tokens/day |
|---|---|---|
| Score + extract 80 jobs (10 per call) | 8 | ~170k in / ~35k out |
| Tailor 50 jobs (bank cached + requirements JSON) | 50 | ~330k in / ~75–150k out |
| **Total** | ~58 | **~0.5–0.7M** |

API cost at Nov 2026 list prices: Haiku 5.5 for everything is about $0.10–0.20/day. Haiku scoring plus Sonnet 5.5 tailoring is about $1–2/day, or about half that with batches.

**Subscription plan:**
- **Max** for the build weeks.
- **After Max ends:** Pro with the `claude_cli` backend (haiku/sonnet aliases) is likely enough (unverified), or switch to `api`, about $10–25/month.

## 9. Setup on Windows (Phase 0)
1. Install the **Claude desktop app**, sign in with my personal account, open the **Code** tab.
2. Create a folder `C:\Users\<me>\Documents\Jobber`, copy PLAN.md and TAILORING.md into it, and open it in the Code tab.
3. Ask Claude to run:
   ```powershell
   winget install Git.Git
   winget install astral-sh.uv
   uv init --python 3.12
   uv add httpx pydantic pyyaml jinja2 playwright google-api-python-client google-auth-oauthlib python-dotenv pypdf
   uv add anthropic           # only for the api backend
   uv run playwright install chromium
   git init
   ```
4. For the `claude_cli` backend, ask Claude to install the Claude Code command-line program (current Windows instructions are in Anthropic's docs) and log in once. If the desktop app already provides a `claude` command, use that.
5. **Gmail:** Google Cloud Console → new project → enable the Gmail API → OAuth consent (External, add myself as a test user) → "Desktop app" credential → save as `state/gmail_credentials.json`. The first run opens a browser for consent.
6. **Scheduler** (`scripts/register_task.ps1`):
   ```powershell
   $action  = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$HOME\Documents\Jobber\scripts\run_daily.ps1`""
   $trigger = New-ScheduledTaskTrigger -Daily -At 6:30am
   $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 2)
   Register-ScheduledTask -TaskName "JobberDaily" -Action $action -Trigger $trigger -Settings $settings
   ```
   `run_daily.ps1`: set `PYTHONUTF8=1`, `cd` to the repo, run `uv run jobber daily`, log to `state/logs/YYYY-MM-DD.log`, show a toast or open the report when done.

## 10. Build phases & checkpoints
- [ ] **Phase 0 — Setup (1 evening):** tools, repo skeleton, `profile.yaml`, `config.yaml`.
- [ ] **Phase 1 — Discovery (2–3 evenings):** Greenhouse/Lever/Ashby collectors, SQLite, dedup, filter, plain report.
  - **Check:** at least 40 relevant new jobs/day on 2 consecutive days? If not, expand companies or sources first.
- [ ] **Phase 1b:** Gmail alerts + `discover.py`.
- [ ] **Phase 2a — Bullet bank (2–3 hours with Claude):** skills inventory + achievement interview (TAILORING.md §2.1–2.2).
- [ ] **Phase 2b — Scoring + tailoring (2–3 evenings):** prompts, validator, keyword queue, PDF template.
  - **Check:** validator tests pass (TAILORING.md §14), and I'd send 8 of 10 resumes unedited.
- [ ] **Phase 3 — Daily automation (1 evening):** `daily` command, Task Scheduler, logs, report.
  - **Check:** runs unattended 3 days in a row.
- [ ] **Phase 4 — Assisted apply (2–3 evenings):** Greenhouse first, then Lever, then Ashby.
  - **Check:** review-and-submit takes under 90 seconds per job.
- [ ] **Phase 5 — Tracking:** Gmail scan for replies and rejections → statuses. Weekly stats: applied, responses, response rate by source, fit band and preset.
- [ ] **Later, when a second person uses Jobber — AI optional:** discovery needs no AI already.
  - `jobber interview`: fixed questions (roles, achievements, numbers, skills) that write `user/resume.yaml`. No PDF import or rewriting.
    - For each number: ask if they remember it; if not, show an example range to accept, correct or skip. Save only what they approve, marked `estimated`.
  - No-AI resumes: pick the person's own bullets by matching the job's keywords; nothing is reworded.
  - AI stays opt-in (their own access or a local model). A hosted website would supply and pay for it.
- [ ] **Ongoing check (after ~300 applications):** response rate under 1% → stop scaling, improve the bank and targeting.

## 11. Daily routine (me)
1. ~07:30: open `output\<today>\index.html`.
2. **Answer the keyword queue** (2–5 minutes). Edit `state/keyword_queue.yaml` or tell Claude in the app, e.g. "gRPC used at acme; Terraform familiar; Elixir no". Then `jobber keywords apply`.
3. `jobber apply --batch 10` → review each tab → Submit. Repeat. About 45–75 minutes total.
4. "Manual" section (Workday etc.) with the Simplify extension.
5. 3–5 referral or recruiter messages for the top-fit roles.

## 12. Maintenance
- When pre-fill breaks, the report and PDFs still work. Apply manually and fix later.
- Keep sample responses in `tests/fixtures/`. Run `uv run pytest` after changes.
- Weekly: review `state/llm_log.csv`, `state/tailor_feedback.csv` and the gap report (TAILORING.md §6.3).
