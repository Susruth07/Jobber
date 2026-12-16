"""[3] score: the AI reads each filtered job once and returns fit plus its requirements (TAILORING.md section 3).

Cheap model, 10 jobs per call. Rules that must not depend on the AI (years gap, minimum fit) are applied here in code.
"""
from __future__ import annotations

import json
from datetime import date

from jobber import db, llm
from jobber.config import config, load_yaml, output_dir
from jobber.jd_clean import trim
from jobber.validate import _years

FAMILIES = ("backend", "fullstack", "platform", "other")
PROMPT = """You are screening job postings for one software engineer. Be strict and honest about fit.

CANDIDATE
{profile}

For EACH job below return one JSON object. Reply with ONLY a JSON array of those objects, in the same order.
Fields:
- job_id: the id shown
- fit: 0-100, how well the candidate's real experience meets the must-have requirements
- level: "match", "stretch" or "reach"
- blockers: short strings for hard problems only (security clearance, citizenship required, a must-have skill the candidate clearly lacks, a seniority far from the candidate's). Empty list if none.
- reason: one sentence
- title_exact: the job title as written
- role_family: one of {families}
- seniority: junior | mid | senior | staff | other
- years_required: a number, or null
- domain: up to 3 short words (for example payments, health)
- requirements: at most 10 objects {{"id": "r1", "type": "must|resp|nice", "weight": 3|2|1, "text": "...", "keywords": ["..."]}}. Keywords are copied word for word from the posting. Ignore boilerplate (benefits, equal-opportunity text, soft-skill cliches).
- all_tech_keywords: EVERY technology, tool or framework named anywhere in the posting, word for word

JOBS
{jobs}
"""


def candidate_text(bank: dict) -> str:
    meta = bank.get("meta") or {}
    roles = "; ".join(f"{r['title']} at {r['company']}" for r in bank["roles"])
    skills = ", ".join(s["name"] for s in bank.get("skills", []) if s.get("level") == "core")
    return f"{_years(bank)} years of experience. Roles: {roles}. {meta.get('summary', '')} Skills: {skills}."


def clean(item, ids: set[int], years: int) -> dict | None:
    """One result from the AI, checked and tidied. None if it cannot be used."""
    try:
        job_id, fit = int(item["job_id"]), int(item["fit"])      # the AI often returns the id as text
    except (KeyError, TypeError, ValueError):
        return None
    if job_id not in ids:
        return None
    reqs = [r for r in item.get("requirements") or [] if isinstance(r, dict) and r.get("text")][:10]
    blockers = [str(b) for b in item.get("blockers") or []]
    need = item.get("years_required")
    if isinstance(need, (int, float)) and need > years + 2:
        blockers.append(f"asks for {need:g} years, you have {years}")
    domain = item.get("domain") or []
    domain = [d.strip() for d in domain.split(",")] if isinstance(domain, str) else list(domain)
    return {"job_id": job_id, "fit": max(0, min(100, fit)), "level": item.get("level", "stretch"),
            "blockers": blockers, "reason": str(item.get("reason", ""))[:300],
            "title_exact": item.get("title_exact", ""),
            "role_family": item.get("role_family") if item.get("role_family") in FAMILIES else "other",
            "seniority": item.get("seniority", "other"), "years_required": need,
            "domain": domain[:3], "requirements": reqs,
            "all_tech_keywords": [str(k) for k in item.get("all_tech_keywords") or []]}


def score_jobs(jobs: list[dict], texts: dict[int, str], bank: dict, complete, model: str, batch: int = 10) -> tuple[list[dict], int]:
    """Returns (scored results, number of jobs the AI gave no usable answer for)."""
    years, profile = _years(bank), candidate_text(bank)
    results, bad = [], 0
    for i in range(0, len(jobs), batch):
        chunk = jobs[i:i + batch]
        listing = "\n\n".join(f"### JOB id={j['id']}\n{j['company']} | {j['title']} | {j['location']}\n{trim(texts.get(j['id'], ''))}"
                              for j in chunk)
        try:
            reply = complete(PROMPT.format(profile=profile, families=", ".join(FAMILIES), jobs=listing), model)
        except llm.LLMError as e:
            print(f"  batch {i // batch + 1} skipped: {e}")
            bad += len(chunk)
            continue
        ids = {j["id"] for j in chunk}
        got = [c for c in (clean(x, ids, years) for x in (reply if isinstance(reply, list) else [])) if c]
        bad += len(chunk) - len({g["job_id"] for g in got})
        results += got
    return results, bad


def run(date_: str | None = None, limit: int | None = None, complete=llm.complete_json) -> list[dict]:
    day = output_dir() / (date_ or date.today().isoformat())
    src = day / "filtered.json"
    if not src.exists():
        raise SystemExit(f"No {src}. Run `jobber filter` first.")
    jobs = json.loads(src.read_text(encoding="utf-8"))["jobs"][:limit]
    bank = load_yaml("resume.yaml", {}) or {}
    if not bank.get("roles"):
        raise SystemExit("resume.yaml has no roles yet (Phase 2a).")
    con = db.connect()
    texts = {r["id"]: r["description_text"] or "" for r in con.execute(
        f"SELECT id, description_text FROM jobs WHERE id IN ({','.join('?' * len(jobs))})", [j["id"] for j in jobs])}
    lim = (load_yaml("search.yaml", {}) or {}).get("limits", {})
    min_fit, target = int(lim.get("min_fit", 65)), int(lim.get("jobs_per_day", 50))
    scored, bad = score_jobs(jobs, texts, bank, complete, (config().get("llm") or {}).get("score_model", "haiku"))
    by_id = {j["id"]: j for j in jobs}
    kept = sorted((s for s in scored if s["fit"] >= min_fit and not s["blockers"]), key=lambda s: -s["fit"])[:target]
    out = [{**by_id[s["job_id"]], "score": s} for s in kept]
    skipped = [{"company": by_id[s["job_id"]]["company"], "title": by_id[s["job_id"]]["title"], "fit": s["fit"],
                "blockers": s["blockers"], "reason": s["reason"]} for s in scored if s not in kept]
    (day / "scored.json").write_text(json.dumps({"jobs": out, "not_kept": skipped, "counts": {
        "sent": len(jobs), "scored": len(scored), "no_answer": bad, "blocked": sum(1 for s in scored if s["blockers"]),
        "below_min_fit": sum(1 for s in scored if s["fit"] < min_fit and not s["blockers"]), "kept": len(out)}},
        indent=2), encoding="utf-8")
    print(f"score: {len(jobs)} sent, {len(scored)} scored, {bad} without an answer, {len(out)} kept (fit >= {min_fit})")
    for j in out[:10]:
        print(f"  {j['score']['fit']:>3}  {j['company']} | {j['title']}  [{j['score']['role_family']}]")
    return out
