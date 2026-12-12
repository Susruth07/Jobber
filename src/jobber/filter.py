"""[2] filter (no LLM): title, type, location, freshness, phrases, company cap, keyword pre-score."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

from jobber import db, search, watchlist
from jobber.config import load_yaml, output_dir, shared_file

CASE_SENSITIVE_MAX = 3   # terms this short (Go, C, R, Git) match case-sensitively


def _any(patterns, text) -> bool:
    return any(re.search(p, text or "") for p in patterns or [])


def location_ok(location: str, workplace: str, rules: dict) -> bool:
    inc, exc = rules["locations_include"], rules["locations_exclude"]
    segs = [s.strip() for s in re.split(r";|\||\bor\b|/", location or "") if s.strip()]
    if not segs:
        return True                     # unknown location: let scoring decide
    for s in segs:
        if not rules["remote"] and "remote" in s.lower():
            continue
        if _any(inc, s) and not _any(exc, s):
            return True
    if rules["remote"] and workplace == "remote" and not any(_any(exc, s) for s in segs):
        return True
    return False


def load_terms(role_pack: str = "software") -> dict[str, float]:
    """term -> weight. Bank skills (core 3, familiar 1.5, aliases same) + tech_terms.txt (1)."""
    terms: dict[str, float] = {}
    p = shared_file(f"roles/{role_pack}/tech_terms.txt")
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln and not ln.startswith("#"):
                terms[ln] = 1.0
    bank = load_yaml("resume.yaml", {}) or {}
    for s in bank.get("skills") or []:
        w = 3.0 if s.get("level") == "core" else 1.5
        for t in [s.get("name")] + list(s.get("aliases") or []):
            if t:
                terms[t] = max(terms.get(t, 0), w)
    return terms


def _term_re(term: str) -> re.Pattern:
    body = re.escape(term)
    flags = 0 if len(term) <= CASE_SENSITIVE_MAX else re.I
    return re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", flags)


def prescore(text: str, compiled: list[tuple[str, float, re.Pattern]]) -> tuple[float, list[str]]:
    hits = [(t, w) for t, w, rx in compiled if rx.search(text)]
    return sum(w for _, w in hits), [t for t, _ in sorted(hits, key=lambda x: -x[1])]


def funnel_steps(r: dict) -> list[tuple[str, str, str]]:
    """(key, label, plain-English explanation) for each filter step, worded from the person's settings."""
    lim = r["limits"]
    hours, cap = lim.get("max_age_hours", 48), lim.get("per_company_cap_30d", 2)
    titles = ", ".join(t for t, _ in r["titles_include"][:6])
    excluded = ", ".join(t for t, _ in r["titles_exclude"])
    where = f"anywhere in {r['country_name']}" if r["anywhere"] else ", ".join(r["places"]) or "nowhere listed"
    if r["remote"]:
        where += ", or remote"
    reasons = [text for on, text in ((r["sponsorship"], "they can't sponsor a visa"),
                                     (not r["citizen"], "they need US citizenship"),
                                     (r["clearance"], "they need a security clearance")) if on]
    phrases = ("Drops postings that say " + " or ".join(reasons) + "." if reasons
               else "Drops postings containing your dealbreaker phrases.")
    return [
        ("open_unprocessed", "Postings checked",
         "Every open posting we collected from all the company job boards that hasn't been looked at yet."),
        ("fresh", f"Posted in the last {hours} hours",
         f"Job boards list old postings too. We only keep the ones published in the last {hours} hours."),
        ("title", "Right job title", f"Title must match what you search for ({titles}...). Titles with these words are dropped: {excluded}."),
        ("full_time", "Right job type", "Drops postings the job board labels as a job type you didn't ask for."),
        ("location", "Location works for you", f"Keeps jobs {where}."),
        ("phrases", "No dealbreaker wording", phrases),
        ("company_cap", "Within the company limit",
         f"At most {cap} applications per company in 30 days. Companies on your watchlist skip this limit."),
        ("top_n", "Best matches kept",
         f"Ranks what's left by how many of your skills appear in the posting, and keeps the top {lim.get('jobs_kept', 80)}. "
         "Watchlist companies are always kept."),
    ]


EXAMPLES_PER_STEP = 6


def run(con=None, now: datetime | None = None, verbose=True) -> list[dict]:
    con = con or db.connect()
    rules = search.rules()
    limits = rules["limits"]
    now = now or datetime.now(timezone.utc)
    cutoff = (now - timedelta(hours=float(limits.get("max_age_hours", 48)))).isoformat(timespec="seconds")
    cap = int(limits.get("per_company_cap_30d", 2))
    top_n = int(limits.get("jobs_kept", 80))
    today = now.astimezone().date().isoformat()
    wl = watchlist.keys()
    prio = lambda r: watchlist.is_priority(r["company"], r["board"], wl)

    rows = con.execute("SELECT * FROM jobs WHERE closed_at IS NULL AND status='found'").fetchall()
    counts = {"open_unprocessed": len(rows)}
    examples: dict[str, list[dict]] = {}
    stage = rows

    def step(name, pred, reason):
        nonlocal stage
        keep, drop = [], []
        for r in stage:
            (keep if pred(r) else drop).append(r)
        for r in drop:
            con.execute("UPDATE jobs SET filter_reason=?, filtered_on=? WHERE id=?", (reason, today, r["id"]))
        if name != "fresh":
            examples[name] = [{"company": r["company"], "title": r["title"], "location": r["location"]}
                              for r in drop[:EXAMPLES_PER_STEP]]
        counts[name] = len(keep)
        stage = keep

    step("fresh", lambda r: r["first_seen_at"] >= cutoff and (r["posted_at"] or r["first_seen_at"]) >= cutoff,
         "stale")
    step("title", lambda r: search.title_ok(r["title"], rules), "title")
    step("full_time", lambda r: not _any(rules["bad_types"], (r["employment_type"] or "").lower()), "employment_type")
    step("location", lambda r: location_ok(r["location"], r["workplace"] or "", rules), "location")
    step("phrases", lambda r: not _any(rules["exclude_phrases"], f"{r['title']}\n{r['description_text']}"),
         "excluded_phrase")

    since30 = (now - timedelta(days=30)).isoformat(timespec="seconds")
    applied = {row["c"]: row["n"] for row in con.execute(
        "SELECT lower(company) c, count(*) n FROM jobs WHERE status='applied' AND applied_at>=? GROUP BY 1", (since30,))}
    step("company_cap", lambda r: prio(r) or applied.get(r["company"].lower(), 0) < cap, "company_cap")

    compiled = [(t, w, _term_re(t)) for t, w in load_terms(rules["role_pack"]).items()]
    scored = []
    for r in stage:
        s, hits = prescore(f"{r['title']}\n{r['description_text']}", compiled)
        scored.append((s, hits, r))
    scored.sort(key=lambda x: (x[0], x[2]["posted_at"] or x[2]["first_seen_at"]), reverse=True)
    kept, cut = [], []
    for item in scored:
        (kept if (len(kept) < top_n or prio(item[2])) else cut).append(item)
    for s, hits, r in cut:
        con.execute("UPDATE jobs SET prescore=?, filter_reason='below_top_n', filtered_on=? WHERE id=?",
                    (s, today, r["id"]))
    out = []
    for rank, (s, hits, r) in enumerate(kept, 1):
        con.execute("UPDATE jobs SET prescore=?, filter_reason='pass', filtered_on=? WHERE id=?", (s, today, r["id"]))
        out.append({"rank": rank, "id": r["id"], "company": r["company"], "title": r["title"],
                    "location": r["location"], "workplace": r["workplace"], "source": r["source"],
                    "posted_at": r["posted_at"], "first_seen_at": r["first_seen_at"], "url": r["url"],
                    "apply_url": r["apply_url"], "prescore": round(s, 1), "keywords": hits[:12],
                    "priority": prio(r)})
    counts["top_n"] = len(out)
    con.commit()

    funnel, prev = [], None
    for key, label, why in funnel_steps(rules):
        n = counts[key]
        funnel.append({"key": key, "label": label, "why": why, "remaining": n,
                       "dropped": (prev - n) if prev is not None else 0,
                       "examples": examples.get(key, [])})
        prev = n
    day = output_dir() / today
    day.mkdir(parents=True, exist_ok=True)
    (day / "filtered.json").write_text(
        json.dumps({"counts": counts, "funnel": funnel, "jobs": out,
                    "max_age_hours": limits.get("max_age_hours", 48), "sponsorship": rules["sponsorship"]}, indent=2),
        encoding="utf-8")
    if verbose:
        print("filter:")
        for k, v in counts.items():
            print(f"  {k:<17} {v}")
    db.log_run(con, "filter", counts)
    return out
