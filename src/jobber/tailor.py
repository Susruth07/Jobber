"""[4] tailor: the AI picks and lightly rewords bullets from the bank for one job, the validator checks it,
and the resume PDF is made (TAILORING.md sections 4, 5, 7, 12).

If the AI cannot produce a selection that passes the validator after one retry, the resume falls back to the
bank's preset for that kind of job and is marked "needs review". Nothing unchecked reaches a PDF.
"""
from __future__ import annotations

import json
import re
from datetime import date

from jobber import keywords, llm, render, report
from jobber.config import config, load_yaml, output_dir
from jobber.validate import _years, validate

PROMPT = """You are tailoring a software engineer's resume to one job posting.
Work only from the RESUME BANK. You select, order, reframe and lightly reword the candidate's real experience.
Anything the bank does not support goes into "proposed" for the candidate to confirm. Never put it on the resume.

RESUME BANK (JSON): skills (level, used_at, aliases, group), roles (responsibilities, role_metrics, achievements with
facts, scope, scope_note, metrics, skills, variants tech/impact/lead), presets.
{bank}

JOB (JSON): {job}
YEARS: {years}

STEPS
1. Map every requirement to its strongest support (achievement, responsibility or skill): direct, adjacent or none.
2. Start from presets[role_family] (use "backend" if the family is "other"). Swap or reorder bullets to cover the most
   weighted requirements, must-haves first. Budget: newest role 7 bullets, second 4, oldest 3 (the resume is one page). Keep all roles, newest first.
   The first two bullets of the newest role should cover the top two must-haves when the bank supports them.
3. Pick variants: senior + ownership or mentoring requirements -> lead; product-facing -> impact; otherwise tech.
4. Reword only where it adds coverage: emphasize the matching part of real work, using the job's language.
   You may write a bullet from a role's responsibilities when it covers a must-have; use that role's role_metrics for numbers.
5. Skills: 3-5 groups, at most 30 skills in all, only those that matter for this job, job matches first. A skill whose level is "familiar"
   goes only in a group named "Familiar".
6. Summary: at most 50 words, 2-3 sentences: <descriptor> with <years> years in <most relevant area>. <1-2 strongest proofs>.
7. For each technology, tool or method the job names that is NOT in the bank's skills (not general words like "logs"
   or "metrics"), add a "proposed" entry. Do NOT use it in summary, skills or bullets.

HARD RULES
- Achievements have a "team". Lead the newest role with "current" team work, listed first. Use at most 2 bullets whose team
  is "previous", after the current ones, and only where they cover a must-have better than any current work.
- Order the bullets in each role from most to least relevant; the last ones are dropped if the page overflows.
- Numbers only from metrics / role_metrics of that achievement or role (rounding within 10% is fine) or YEARS.
- A technology may appear in a rewritten bullet only if it is in that achievement's skills or its skill's used_at includes that role.
- Verb strength must not exceed the achievement's scope. A led_component rewrite must name the part that was owned.
- Start each bullet with a past-tense verb; never repeat a verb within a role; at most 200 characters.
- Never change titles, companies or dates. "Senior" only if meta.can_claim_senior.
- Do not use: spearheaded, leveraged, utilized, synergy, passionate, results-driven, dynamic, cutting-edge, seamless,
  "responsible for", "worked on", "various", first person.

Reply with ONLY JSON:
{{"preset": "...", "summary": "...", "skills": {{"Group": ["Skill", ...]}},
 "roles": [{{"role_id": "...", "bullets": [{{"ref": "achievement.variant"}} | {{"ref": "achievement.variant", "rewrite": "..."}} | {{"from_responsibility": "exact text", "text": "..."}}]}}],
 "proposed": [{{"keyword": "...", "skills_line": "Group"}}],
 "coverage": [{{"req": "r1", "evidence": ["achievement-id"], "strength": "direct|adjacent|proposed|none"}}],
 "gaps": ["requirement text with no support at all"]}}
"""


def bank_for_prompt(bank: dict) -> str:
    """The bank without what the AI does not need (notes to self, Apple-only wording, estimate explanations)."""
    keep = lambda ms: [{"value": m["value"], "what": m["what"]} for m in ms or []]
    roles = []
    for r in bank["roles"]:
        roles.append({**{k: r[k] for k in ("id", "company", "title", "start", "end")},
                      "responsibilities": r.get("responsibilities", []), "role_metrics": keep(r.get("role_metrics")),
                      "achievements": [{"id": a["id"], "team": a.get("team"), "scope": a.get("scope"), "scope_note": a.get("scope_note"),
                                        "facts": " ".join(a.get("facts", "").split()), "metrics": keep(a.get("metrics")),
                                        "skills": a.get("skills", []),
                                        "variants": {k: v for k, v in a["variants"].items() if k != "apple"}}
                                       for a in r["achievements"]]})
    skills = [{k: s[k] for k in ("name", "level", "used_at", "aliases", "group") if k in s} for s in bank["skills"]]
    return json.dumps({"meta": {"can_claim_senior": (bank.get("meta") or {}).get("can_claim_senior", False)},
                       "skills": skills, "roles": roles, "presets": bank.get("presets", {})}, separators=(",", ":"))


MAX_PREVIOUS_TEAM = 2


def team_errors(bank: dict, sel: dict) -> list[str]:
    """In the newest role: current-team work first, and little from an earlier team."""
    team = {a["id"]: a.get("team") for a in bank["roles"][0]["achievements"]}
    teams = [team.get(str(b if isinstance(b, str) else b.get("ref", "")).rpartition(".")[0])
             for b in sel["roles"][0]["bullets"]]
    if teams.count("previous") > MAX_PREVIOUS_TEAM:
        return [f"newest role: at most {MAX_PREVIOUS_TEAM} bullets from the previous team"]
    if "previous" in teams and "current" in teams[teams.index("previous"):]:
        return ["newest role: put all current-team bullets before previous-team ones"]
    return []


def tailor_job(bank: dict, job: dict, complete, model: str) -> dict:
    """job: a scored job (job["score"] has the requirements). Returns the selection, plus "needs_review"/"errors" if it fell back."""
    s = job["score"]
    summary = {k: s.get(k) for k in ("title_exact", "role_family", "seniority", "years_required", "domain",
                                      "requirements", "all_tech_keywords")}
    prompt = PROMPT.format(bank=bank_for_prompt(bank), job=json.dumps(summary, separators=(",", ":")), years=_years(bank))
    errors: list[str] = []
    for attempt in range(2):
        ask = prompt if not attempt else prompt + "\n\nYour last answer broke these rules. Fix them and answer again:\n- " + "\n- ".join(errors)
        try:
            sel = complete(ask, model)
        except llm.LLMError as e:
            errors = [str(e)]
            break
        if not isinstance(sel, dict):
            errors = ["the answer was not a JSON object"]
            continue
        errors = validate(bank, sel) or team_errors(bank, sel)      # team check needs a valid selection
        if not errors:
            return {**sel, "job_id": job["id"]}
    family = s.get("role_family") if s.get("role_family") in (bank.get("presets") or {}) else "backend"
    return {**render.preset_selection(bank, family), "preset": family, "job_id": job["id"],
            "needs_review": True, "errors": errors, "proposed": [], "coverage": [], "gaps": []}


def cost_line(n: int, budget: int) -> str:
    """What to say about spending after the n-th resume of the day ("" = nothing)."""
    if n != budget and n <= 20:
        return ""
    return f"    {n} resumes: AI cost today so far about ${llm.day_cost():.2f} (list price)"


def run(date_: str | None = None, limit: int | None = None, force: bool = False, complete=llm.complete_json) -> list[dict]:
    day = output_dir() / (date_ or date.today().isoformat())
    if not (day / "scored.json").exists():
        raise SystemExit(f"No {day / 'scored.json'}. Run `jobber score` first.")
    budget = int((config().get("llm") or {}).get("daily_resumes", 15))
    jobs = json.loads((day / "scored.json").read_text(encoding="utf-8"))["jobs"][:limit or budget]
    bank, profile = load_yaml("resume.yaml", {}) or {}, load_yaml("profile.yaml", {}) or {}
    model = (config().get("llm") or {}).get("tailor_model", "sonnet")
    name = re.sub(r"[^A-Za-z0-9]+", "_", profile.get("name", "Resume")).strip("_")
    (day / "selections").mkdir(exist_ok=True)
    done = []
    for n, job in enumerate(jobs, 1):
        path = day / "selections" / f"{job['id']}.json"
        if path.exists() and not force:
            print(f"  {job['company']}: already tailored (use --force to redo)")
            continue
        sel = tailor_job(bank, job, complete, model)
        company = re.sub(r"[^A-Za-z0-9]+", "_", job["company"]).strip("_")
        pdf = day / "resumes" / str(job["id"]) / f"{name}_Resume_{company}.pdf"
        problems = render.make_pdf(bank, profile, sel, pdf, page_limit=1)
        path.write_text(json.dumps(sel, indent=2), encoding="utf-8")     # after trimming, so it matches the PDF
        note = "needs review (used the preset)" if sel.get("needs_review") else "ok"
        print(f"  {job['company']} | {job['title'][:45]}: {note}" + (f"; {'; '.join(problems)}" if problems else ""))
        done.append(sel)
        if cost_line(n, budget):
            print(cost_line(n, budget))
    print(f"tailor: {len(done)} made, AI cost today about ${llm.day_cost():.2f} (list price, scoring included)")
    print(f"keywords to confirm: {keywords.update(day)} (uv run jobber keywords)")
    report.run(date=day.name)
    return done
