# TAILORING.md — Resume tailoring spec for Jobber
Read together with PLAN.md. Covers the bullet bank, requirement extraction, tailoring rules, claims policy, the keyword discovery loop, the validator, layout, style and prompts.

## 1. Principles
1. **Defensible, not just literal.** Every line must be something I can discuss for 10 minutes in an interview: what I did, how, why, and how I know the result. Wording can be assertive; the substance must hold up.
2. **Three readers, in order:**
   - the ATS parser (clean structure, the JD's own words)
   - the recruiter skim (top third of page 1)
   - the hiring manager (depth)
3. **The LLM selects and adapts; code renders and validates.** The LLM writes free text only for the summary and for limited rewrites, and both are validated.
4. **Nothing new gets claimed without my sign-off.** New keywords, wider scope and new numbers are *proposed* by the LLM and *confirmed* by me (§6). Once confirmed, they're saved in the bank and used automatically from then on.
5. **One fixed template.** Content changes per job; formatting never does.

## 2. The bullet bank — user/resume.yaml
```yaml
meta:
  career_start: 2016-06          # "N years" is computed from this unless years_experience is set
  years_experience: 8            # optional: years actually worked, if there was a gap
  can_claim_senior: true
  page_limit: 2                  # 1 for under ~4 years; 2 from ~5 years if the second page has real content

skills:                          # one entry per skill
  - {name: Python,     level: core,     used_at: [acme, beta]}
  - {name: Go,         level: core,     used_at: [acme]}
  - {name: Kubernetes, level: core,     used_at: [acme, beta], aliases: [K8s, EKS, AKS, GKE]}
  - {name: CI/CD,      level: core,     used_at: [acme, beta], aliases: [GitHub Actions pipelines, Jenkins pipelines]}
  - {name: event-driven architecture, level: core, used_at: [acme], aliases: [event-driven, pub/sub]}
  - {name: Terraform,  level: familiar, used_at: []}
# level:   core = comfortable going deep in an interview; familiar = can discuss basics
# used_at: role IDs where this skill may appear inside bullets. Empty = Skills section only.

roles:
  - id: acme
    company: "Acme Corp"
    title: "Senior Software Engineer"     # official title, NEVER changed
    start: 2022-03                        # dates NEVER changed
    end: present
    location: "Remote"
    context: "Fintech, ~300 engineers; payments platform team of 6"   # LLM-only, not rendered
    responsibilities:                     # what I actually did in this role, beyond the headline achievements
      - "on-call rotation, incident response, postmortems"
      - "design reviews for team services"
      - "onboarding and mentoring new engineers"
      - "API contracts with partner teams"
    role_metrics:                         # numbers usable in responsibility bullets and the summary
      - {value: "3",   what: "engineers mentored", estimated: false}
      - {value: "6",   what: "team size", estimated: false}
      - {value: "20 minutes", what: "typical incident recovery after runbooks (was ~2 hours)", estimated: true,
         basis: "incident tracker averages I remember, Q3–Q4 2024"}
    achievements:
      - id: acme-latency
        scope: led_component              # led | led_component | built | contributed
        scope_note: "Owned the authorization-service part of the payments redesign"
        facts: >
          Redesigned the payment authorization service in Go + Kafka.
          p99 latency 850ms -> ~510ms at ~12M requests/day. Wrote the design doc and rollout plan.
        metrics:
          - {value: "40%",  what: "p99 latency reduction", estimated: false}
          - {value: "12M",  what: "requests/day", estimated: true,
             basis: "~140 rps average, ~1.2k rps peak from dashboards; 140*86400 ≈ 12M"}
        skills: [Go, Kafka, PostgreSQL, event-driven architecture]
        signals: [ownership, design, scale]
        domain: [payments]
        variants:
          tech:   "Led the redesign of the payment authorization service in Go and Kafka, cutting p99 latency 40% at 12M requests/day."
          impact: "Cut checkout latency 40% across 12M daily payment requests by redesigning the authorization service in Go and Kafka."
          lead:   "Owned the authorization-service redesign from design doc through phased rollout, cutting p99 latency 40% at 12M requests/day."

projects: []      # same structure as achievements, optional
education:
  - {school: "...", degree: "B.S. Computer Science", year: 2016}
presets:          # default selection per role family: starting point, fallback, diff base
  backend:   {acme: [acme-latency.tech, acme-events.tech, acme-api.tech, acme-oncall.tech], beta: [beta-api.tech, beta-perf.tech]}
  fullstack: {acme: [], beta: []}
  platform:  {acme: [], beta: []}
```
- **IDs:** `<role>-<topic>`, kebab-case. Variant refs are written `id.variant`. IDs are permanent: never rename or reuse them.
- **`responsibilities`:** the pool for **reframing** (§5). It lets a bullet emphasize real work that matches a JD's responsibilities, even when that work wasn't a headline achievement.
- **`metrics` / `role_metrics`:** every number the resume may use. `metrics` belong to one achievement; `role_metrics` cover the role as a whole (team size, people mentored, on-call results) for responsibility bullets and the summary. `estimated: true` numbers carry a `basis`, so I can explain how I arrived at them.
- **Size:** 8–15 achievements for each of the last 2 roles, 4–8 for older ones, 2–3 variants each. About 6–8k tokens (cached prefix).

### 2.1 Skills inventory (one time, about 20 minutes)
Prompt to use in the Claude app:
> Generate a checklist of about 300 technologies, tools and practices relevant to backend, full-stack and platform software engineering roles (languages, frameworks, datastores, messaging, cloud services by provider, infra/IaC, observability, CI/CD, testing, security, architecture patterns, methodologies). Group them. Then go through it with me group by group. For each item I'll answer: core@<roles>, familiar, or no. Write the results into the `skills` list of user/resume.yaml with aliases.

This captures most of what I know up front, so the daily keyword queue (§6) stays short.

### 2.2 Achievement interview (one time, 2–3 hours)
Prompt to use in the Claude app:
> Interview me to build the `roles` section of user/resume.yaml following TAILORING.md §2. My current resume is attached. Go one role at a time.
> 1. List my responsibilities in that role (everything I touched regularly).
> 2. For each achievement ask: the problem; what I did and what I owned; the technologies; the scale; the result.
> 3. **Ask first whether I remember the number. If I don't, suggest a conservative estimate (a short table of before → after or typical values), and save it only after I approve or correct it.** Base it on what I know about the system, e.g. traffic from rps × seconds/day, latency from dashboards I remember, cost from instance counts × price, time saved from deploy frequency × minutes saved. Show the arithmetic, keep it conservative, and store it as `estimated: true` with the `basis`.
> 4. Set `scope` honestly: led / led_component (with scope_note naming the part I owned) / built / contributed.
> 5. Write tech, impact and lead variants.
> After each role, show me the YAML for approval. Finish by proposing presets.

Good sources to dig through first: performance reviews, promotion packets, design docs, PR history, incident write-ups, OKRs, dashboards I remember.

## 3. Requirement extraction (done in the scoring step)
Returned per job by the scoring call, in the same pass over the JD:
```json
{
  "job_id": 123, "fit": 82, "level": "match", "blockers": [], "reason": "Go/Kafka payments backend, senior scope",
  "title_exact": "Senior Software Engineer, Payments",
  "role_family": "backend",
  "seniority": "senior",
  "years_required": 5,
  "domain": ["payments"],
  "requirements": [
    {"id": "r1", "type": "must", "weight": 3, "text": "5+ yrs backend services in Go or Java", "keywords": ["Go", "Java", "backend services"]},
    {"id": "r2", "type": "must", "weight": 3, "text": "Event-driven systems with Kafka", "keywords": ["Kafka", "event-driven"]},
    {"id": "r3", "type": "resp", "weight": 2, "text": "Lead technical design", "keywords": ["technical design", "design reviews"]},
    {"id": "r4", "type": "resp", "weight": 2, "text": "Mentor engineers", "keywords": ["mentor"]},
    {"id": "r5", "type": "nice", "weight": 1, "text": "gRPC service APIs", "keywords": ["gRPC"]},
    {"id": "r6", "type": "nice", "weight": 1, "text": "AWS", "keywords": ["AWS"]}
  ],
  "all_tech_keywords": ["Go", "Java", "Kafka", "gRPC", "AWS", "PostgreSQL", "Datadog"]
}
```
Rules:
- At most 10 requirements per job.
- Keywords are copied word for word from the JD.
- Ignore boilerplate (soft-skill clichés, benefits, EEO statements).
- `all_tech_keywords` lists **every** technology mentioned, including ones outside the requirements. It feeds the keyword loop (§6).
- Tailoring receives this JSON, not the full JD.

## 4. Tailoring rules (what the LLM decides)
1. **Map** each requirement to its strongest support in the bank (achievements, responsibilities, skills): `direct`, `adjacent`, or `none`.
2. **Select** to cover the most weighted requirements, must-haves first.
   - Bullet budget: 1 page = latest role 4–6, previous 3–4, older 1–2 (12–16 total). 2 pages = latest 5–6, previous 4–5, older 3–4, about 14–18 total, filling 1.5 pages.
   - Start from `presets[role_family]`.
   - If achievements carry `team: current|previous`, the newest role lists current-team work first and at most 2 previous-team bullets.
3. **Order:**
   - Roles stay newest first. Never reorder or omit roles.
   - Within a role, most relevant first.
   - The first 2 bullets of the latest role cover the top 2 must-haves when support exists.
4. **Choose variants:**
   - senior with ownership or mentoring requirements → `lead`
   - product-facing team → `impact`
   - otherwise → `tech`
5. **Reframe** (§5): rewrite a bullet to emphasize the part of the work that matches the JD.
   - May draw on the role's `responsibilities` and the bullet's `facts`.
   - May turn a responsibility into a bullet when it covers a must-have or core responsibility.
6. **Keywords:**
   - Use the JD's term wherever an alias or confirmed skill supports it.
   - Each top keyword appears 1–3 times across summary, skills and bullets. No stuffing.
7. **Skills section:**
   - `core` skills, plus `familiar` ones under a "Familiar:" label.
   - JD matches first, irrelevant ones dropped, 3–5 grouped lines.
8. **Summary:**
   - 2–3 lines, at most 50 words.
   - Pattern: `<descriptor> with <N> years <most relevant area>. <1–2 strongest relevant proofs>. <domain match>.`
   - "Senior" only if `can_claim_senior`.
9. **Unconfirmed keywords → propose, don't silently claim.** For any JD keyword not in `skills`, add an entry to `proposed`:
   - the Skills line it would join
   - optionally, a bullet rewrite that would include it, for a role where it plausibly fits
   - My answer in the queue decides whether it gets rendered (§6).
10. **Gaps:** must-haves with no support at all → `gaps` (interview prep and the weekly gap report).

### Output schema
```json
{
  "job_id": 123,
  "preset": "backend",
  "summary": "Senior software engineer with 10 years building backend payment systems in Go and Java. Led the redesign of payment authorization, cutting p99 latency 40% at 12M requests/day.",
  "skills": {"Languages": ["Go", "Java", "Python"], "Systems": ["Kafka", "event-driven architecture", "PostgreSQL"], "Cloud": ["AWS", "Kubernetes"]},
  "roles": [
    {"role_id": "acme", "bullets": [
      {"ref": "acme-latency.lead"},
      {"ref": "acme-events.tech", "rewrite": "Built an event-driven settlement pipeline on Kafka processing 3M events/day with exactly-once delivery."},
      {"from_responsibility": "design reviews for team services", "text": "Ran design reviews for the team's payment services and mentored 3 engineers through their first production launches."}
    ]},
    {"role_id": "beta", "bullets": [{"ref": "beta-api.tech"}]}
  ],
  "proposed": [
    {"keyword": "gRPC", "req": "r5", "skills_line": "Systems",
     "bullet": {"role_id": "acme", "ref": "acme-api.tech",
                "text": "Built internal gRPC and REST APIs for the ledger service used by 9 downstream teams."}}
  ],
  "coverage": [
    {"req": "r1", "evidence": ["acme-latency", "beta-api"], "strength": "direct"},
    {"req": "r5", "evidence": [], "strength": "proposed"}
  ],
  "gaps": [],
  "custom_answers": {"q_12345": "..."},
  "why_company": "..."
}
```

## 5. Claims policy
| Category | Rule |
|---|---|
| **Selection, ordering, variants, aliases** | Free. |
| **Reframing responsibilities** | Allowed. A bullet may emphasize the part of my real work that matches the JD and use the JD's language, drawing on `facts` and the role's `responsibilities`. It may **not** introduce a duty that isn't in the bank for that role. |
| **Scope wording** | Verb strength follows `scope`. `led_component` may use led-level verbs **when the object is the owned part** (e.g. "Led the authorization-service redesign", not "Led the payments platform redesign"). |
| **Numbers** | Only values in `metrics` / `role_metrics`, which include my **estimates** (each with a `basis`). The LLM may round to a cleaner figure within ±10% (e.g. 37% → "nearly 40%", 11.6M → "~12M"). It may **not** create a number that isn't in `metrics`. New estimates are added during the bank interview or through the queue (§6). |
| **New keywords / technologies** | Proposed by the LLM, **confirmed by me** in the keyword queue (§6). After confirmation they're in the bank and used automatically. Answer `used@<role>` to allow it inside that role's bullets, `core` or `familiar` for the Skills section only, `no` to never ask again. |
| **Titles, companies, dates** | **Never changed.** |
| **Hidden or white-text keywords, invisible text** | **Never.** |

## 6. Keyword discovery & confirmation loop
Goal: never miss a keyword I actually have just because I forgot to list it, and still only claim what I sign off on.

### 6.1 Queue
After tailoring, `keywords.py` merges every unknown term from `all_tech_keywords` and `proposed` into `state/keyword_queue.yaml`:
```yaml
- keyword: gRPC
  seen_count: 7            # jobs today
  seen_total: 19           # all time
  example_jobs: [123, 456]
  suggested_roles: [acme]  # where the LLM thinks it plausibly fits
  answer: ""               # used@acme | used@acme,beta | core | familiar | no
```
- Sorted by `seen_count`. Shown at the top of the daily report.
- Terms answered `no` are stored in `state/keyword_no.txt` and never asked again.

### 6.2 Answering (daily, 2–5 minutes, before applying)
- Edit the YAML, **or** tell Claude in the app: "gRPC used at acme; Terraform familiar; Elixir no".
- `jobber keywords apply`:
  1. writes answers into `skills` in resume.yaml (with `used_at` / `level`)
  2. re-validates today's stored `proposed` entries against the updated bank
  3. re-renders affected PDFs with the accepted additions, without calling the LLM
- Unanswered proposals are **not rendered**. That job's PDF stays on its confirmed content.
- If I apply before answering, the resume simply doesn't include the pending keyword.

### 6.3 Weekly gap report
- `jobber keywords gaps` ranks `no` and `familiar` terms by how often they appear in **high-fit** jobs.
- For the top 1–3 it suggests a small weekend project (a repo using that tech in a realistic service). Once built, the project goes in `projects` and the skill can be marked `familiar` or `core`.
- This is the cheapest way to turn frequent gaps into keyword matches I can talk about in depth.

## 7. Validator (src/jobber/validate.py)
Reject → retry once, passing the error list back to the LLM → otherwise fall back to the preset selection and mark "needs review".
- **References:** every `ref`, `role_id` and `from_responsibility` exists. All roles are rendered, newest first, with titles and dates exactly as in the bank.
- **Skills:** every item resolves (directly or through an alias) to a bank skill. `familiar` only under the Familiar label. Unconfirmed terms only inside `proposed`.
- **Numbers** (summary, rewrites, responsibility bullets): each number matches a value in that achievement's `metrics`, that role's `role_metrics`, or the computed years, allowing ±10% rounding.
- **Tech terms in bullets:** ⊆ (achievement `skills` ∪ skills with this role in `used_at`) + aliases. Detected with `defaults/roles/software/tech_terms.txt` + bank skills.
- **Scope:**
  - rewrite verb level ≤ `scope`
  - `led_component` rewrites must mention the owned part (fuzzy match against `scope_note`)
  - verb levels:
    - led = led, architected, owned, drove, headed, mentored
    - built = built, designed, implemented, developed, shipped, migrated, automated, optimized, reduced
    - contributed = contributed, collaborated, supported, helped, partnered
- **Summary:** at most 50 words; "senior" only if `can_claim_senior`.
- **Banned phrases:** spearheaded, leveraged, utilized, synergy, passionate, results-driven, dynamic, cutting-edge, seamless, "responsible for", "worked on", "various", "fast-paced", first-person pronouns.
- **Bullet lint** (§9):
  - each bullet starts with a past-tense verb from `defaults/roles/software/verbs.txt`
  - no verb repeated within a role
  - at most ~210 characters
  - **warning** if a bullet has neither a number nor a scope noun (services, teams, users, engineers, requests…)
  - **warning** if more than half the bullets on the page share the same pattern (e.g. all "Reduced X by Y% by Z")
- **After rendering:**
  - page count ≤ `page_limit` and, when `page_limit` is 2, the last page is at least a third full (pypdf). If over, drop the lowest-coverage bullet from the oldest role and re-render, without calling the LLM.
  - text extracted from the PDF contains name, email and section headings in order.

## 8. Layout spec (templates/resume.html.j2 + resume.css)
- **Page:** US Letter, margins 0.5–0.7in, **single column**. No tables, text boxes, images, icons, multi-column layouts, or header/footer elements.
- **Length:** tailored resumes are **one page** (about 14 bullets: 7, 4, 3), each chosen for the job; overflow is trimmed without the LLM. The base preset PDFs (manual applications) use `meta.page_limit`, with page 2 at least a third full. Never pad.
- **Font:** one family (Calibri/Arial/Helvetica). Body 10.5–11pt (never below 10), name 18–20pt, section headings 11–12pt bold uppercase with a thin rule.
- **Section order:** Header → Summary → Skills → Experience → Projects (optional) → Education → Certifications (optional).
- **Header:** name, then one line: `City, ST | phone | email | linkedin.com/in/x | github.com/x`. Links are real hyperlinks.
- **Role line:**
  - left: **Title**, Company, Location
  - right: `Mar 2022 – Present`
  - same date format and en dash everywhere
- **Bullets:** "•" with a hanging indent, 1–2 lines each, past-tense action verb first.
- **Output:**
  - `output/<date>/resumes/<job_id>/First_Last_Resume_<Company>.pdf` (a folder per job, so two roles at one company don't overwrite each other; the uploaded file name stays clean)
  - PDF title metadata "First Last – Resume", selectable text
  - optional `.docx` export later via python-docx
- Keep one **base PDF per preset** for manual applications.

## 9. Writing style — how every bullet is written

### 9.1 Formats
| Format | Structure | Used for |
|---|---|---|
| **XYZ** (Google) | Accomplished [X] as measured by [Y] by doing [Z] | `impact` variant: result first |
| **CAR / PAR** | Challenge/Problem → Action → Result | `tech` variant: action first, result last |
| **Ownership-first** | Led/Owned [scope] from [start] through [end], [result] | `lead` variant (only if `scope` allows) |
| **STAR** | Situation → Task → Action → Result | **Not on the resume.** Lives in `facts` and in interview prep as the spoken answer |

Mix variants on a page. A page where every bullet is "Reduced X by Y% by Z" reads as templated.

### 9.2 Anatomy
```
[past-tense verb] [what was built/changed] [for whom/where] [using what tech] [, result: metric or scope]
 Migrated          12 services              for checkout     to Kubernetes with GitHub Actions, cutting deploy time from 45 to 8 minutes
```
1. Start with a strong verb. Never repeat a verb within a role. Never "responsible for", "worked on" or "helped with".
2. One accomplishment per bullet, 1–2 lines (~100–200 characters).
3. **The JD's top keyword goes in the first ~8 words** (recruiters skim the start of each line).
4. Name 1–3 technologies: the JD-relevant ones, not the whole stack.
5. End with a result. Aim for 70–80% of bullets with a number; the rest use scope or a before/after.
6. Specific nouns over adjectives ("12 services, 9 teams" beats "large-scale, complex").
7. **Number format:** `40%`, `12M`, `$1.2M`, `850ms`, `45 to 8 minutes`. American English.
8. Avoid wording that reads as AI-generated: the banned list in §7, decorative em dashes, triplet adjective lists.

### 9.3 Number types for software engineers
| Type | Examples |
|---|---|
| Performance | p99 latency 850ms → 510ms; page load −35% |
| Scale | 12M requests/day; 2TB/day ingested; 40 microservices |
| Reliability | uptime 99.9% → 99.95%; incidents −60%; recovery 2h → 20min |
| Cost | $18K/month saved; compute −30% |
| Delivery | deploy 45 → 8 min; weekly → daily releases; build time −50% |
| Adoption | used by 9 teams; 200K monthly users |
| People | mentored 3 engineers; design reviews for a 6-person team |

No number? Use scope ("across 12 services used by 9 teams"), a before/after ("replaced manual weekly releases with on-demand deploys"), or add a defensible estimate to `metrics`.

### 9.4 One achievement, three variants
Facts: *Checkout deploys took ~45 min, manual, weekly. Moved 12 services from VMs to Kubernetes, wrote GitHub Actions pipelines and Helm charts, planned cutover with SRE. Deploys ~8 min, daily; rollbacks ~30 min → ~2 min.*

| Variant | Bullet |
|---|---|
| ❌ weak | Responsible for CI/CD pipelines and Kubernetes deployments for the checkout team. |
| `impact` | Cut deploy time from 45 to 8 minutes and moved checkout from weekly to daily releases by migrating 12 services to Kubernetes with GitHub Actions pipelines. |
| `tech` | Migrated 12 checkout services from VMs to Kubernetes with Helm and GitHub Actions CI/CD, cutting deploy time from 45 to 8 minutes and rollbacks to under 2 minutes. |
| `lead` | Led the Kubernetes migration for 12 checkout services, from rollout plan through cutover with SRE, enabling daily releases and 2-minute rollbacks. |

### 9.5 Weak → strong
| ❌ Before | ✅ After |
|---|---|
| Worked on payment APIs. | Built REST and gRPC payment APIs in Go handling 12M requests/day for 9 internal teams. |
| Improved database performance. | Cut p95 query latency 60% on the orders service by redesigning PostgreSQL indexes and adding Redis caching for hot reads. |
| Helped with on-call and incidents. | Reduced recovery time for payment incidents from ~2 hours to 20 minutes with runbooks and Datadog alerts for the top 10 failure modes. |
| Mentored junior developers. | Mentored 3 engineers through their first production launches and ran weekly design reviews for the 6-person team. |
| Spearheaded leveraging cloud technologies to drive efficiency. | Moved nightly batch jobs from EC2 to AWS Lambda, cutting compute cost ~$4K/month. |

## 10. Consistency rules
- Titles, companies and dates are identical on every resume **and match LinkedIn**.
- **Same company, multiple roles:** before tailoring, `tailor.py` checks the DB for a resume already sent to that company in the last 90 days. If one exists, it reuses that selection and only regenerates the summary. The ATS keeps every version and recruiters can see them.
- Don't frame myself as mid-level and senior at the same company within 30 days.
- **Every resume sent is saved** in `output/<date>/resumes/`. Before an interview, re-read the exact version sent and its `interview_prep` file.

## 11. Review and feedback loop
- **Daily report, per job:**
  - coverage table (requirement → bullet → strength)
  - pending proposals
  - gaps
  - diff against the preset (rewrites and reframes highlighted)
  - validator warnings
- **Overrides without the LLM:** `jobber retailor <job_id> --pin <id> --drop <id> --variant <id>=lead`.
- **First 2 weeks:** review every resume, log bad choices to `state/tailor_feedback.csv`, and update the prompt, presets or bank weekly.
- **Per applied job:** `output/<date>/interview_prep/<company>.md` containing:
  - requirement → my story (from `facts`)
  - **every estimated number used, with its `basis`**
  - every reframed bullet next to its source
  - likely deep-dive questions for each keyword on the page

## 12. Tailor prompt (prompts/tailor.md)
```
You are tailoring a software engineer's resume to one job posting.
Work only from the RESUME BANK. You select, order, reframe and lightly reword the candidate's real experience.
Anything the bank doesn't support goes into "proposed" for the candidate to confirm. Never put it directly on the resume.

INPUTS
- RESUME BANK (YAML): skills (level, used_at, aliases), roles (responsibilities, achievements with facts,
  scope, scope_note, metrics, skills, variants), presets.
- JOB (JSON): title_exact, role_family, seniority, domain, weighted requirements with verbatim keywords, all_tech_keywords.
- YEARS: {years}

STEPS
1. Map every requirement to its strongest support (achievement, responsibility or skill): direct / adjacent / none.
2. Start from PRESET[role_family]; swap or reorder to maximize weighted coverage, must-haves first.
   Budget: latest role 4–6, previous 3–4, older 1–2. Keep all roles, newest first.
   First two bullets of the latest role should cover the top two must-haves when support exists.
3. Pick variants: senior + ownership/mentoring → lead; product-facing → impact; else tech.
4. Reframe where it adds coverage: emphasize the matching part of real work, using the JD's language.
   You may create a bullet from a role's responsibilities when it covers a must-have or core responsibility.
5. Order skills: JD matches first; familiar only under "Familiar".
6. Write the summary (≤50 words).
7. For each JD keyword not in the bank's skills: add a "proposed" entry with the Skills line and, if it plausibly fits a role,
   a bullet rewrite including it. Do NOT include it in summary/skills/roles.

HARD RULES
- Titles, companies and dates exactly as in the bank. Never omit or reorder roles.
- Numbers only from metrics / role_metrics (±10% rounding allowed) or YEARS.
- Bullet style per TAILORING §9: past-tense verb first, no repeated verb within a role, ≤ ~210 characters,
  JD's top keyword early, result at the end; mix result-first and action-first bullets.
- Technologies in a role's bullets only if in that achievement's skills or a skill whose used_at includes that role (aliases ok).
- Verb strength ≤ scope. For led_component, name the owned part.
- No duty that isn't in the role's facts or responsibilities.
- "Senior" only if meta.can_claim_senior.
- Avoid: spearheaded, leveraged, utilized, synergy, passionate, results-driven, dynamic, cutting-edge, seamless, "responsible for", first person.

Return ONLY JSON matching the output schema.
```

## 13. Worked example
**JD (excerpt):** "Senior Software Engineer, Payments. 5+ years backend services in Go or Java. Event-driven systems with Kafka. Lead technical design, mentor engineers. Nice to have: gRPC, AWS."

**Bank, relevant parts:**
- `acme-latency`: led_component; Go, Kafka; payments; 40% (actual), 12M/day (estimated)
- `acme-events`: built; Kafka
- `acme-api`: built; REST, Go
- `beta-api`: built; Java, AWS
- `beta-queue`: built; RabbitMQ
- acme responsibilities include design reviews and mentoring
- gRPC is **not** in skills

**Result:**
- **Acme bullets:**
  - `acme-latency.lead` (r1, r2, r3; names the authorization service as the owned part)
  - `acme-events.tech` (r2)
  - a responsibility bullet "Ran design reviews … mentored 3 engineers …" (r3, r4). The "3" comes from acme's `role_metrics`; without it, the bullet would be phrased without a number.
- **Beta bullets:** `beta-api.tech` (r1, r6). `beta-queue` stays RabbitMQ and may say "event-driven" via alias.
- **Proposed:** gRPC → Skills "Systems", plus a rewrite of `acme-api` mentioning gRPC.
  - Queue answer `used@acme` → `keywords apply` re-renders with both.
  - Answer `familiar` → Skills section only, under "Familiar".
  - Answer `no` → not rendered; gRPC shows up in the weekly gap report if it keeps recurring.
- **Interview prep** lists: the 12M/day estimate and its basis, the reframed design-review bullet next to its source, and deep-dive questions on Go, Kafka, event-driven design and mentoring.

## 14. Validator tests (tests/test_validate.py) — must pass before Phase 2b is done
Feed the validator hand-written bad LLM outputs and assert each is rejected:
- invented number (not in metrics/role_metrics, beyond ±10%)
- unconfirmed technology in a bullet, skills line or summary (outside `proposed`)
- technology used in a role not listed in its `used_at`
- led-level verb on a `built` or `contributed` achievement; `led_component` rewrite that doesn't name the owned part
- changed title or date; omitted or reordered role
- unknown `ref` / `role_id` / `from_responsibility`
- "Senior" in summary when `can_claim_senior: false`
- banned phrase; repeated verb within a role; bullet over length
- page overflow → auto-trim produces ≤ page_limit
Also one **good** output that must pass unchanged.
