"""[5] report: output/YYYY-MM-DD/index.html. Plain-English, colour-coded."""
from __future__ import annotations

import json
import math
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

from jobber import db, keywords
from jobber.config import output_dir
from jobber.models import norm
from jobber.ui import SRC_COLORS, SRC_NAMES, e, page, src_pill

FUNNEL_COLORS = ["#6366f1", "#8b5cf6", "#a855f7", "#d946ef", "#ec4899", "#f43f5e", "#f97316", "#12805c"]

JS = """
const q=document.getElementById('q'),pr=document.getElementById('prio');
function f(){const t=q.value.toLowerCase(),p=pr.checked;let n=0;
document.querySelectorAll('.job').forEach(j=>{const ok=j.dataset.s.includes(t)&&(!p||j.classList.contains('prio'));j.style.display=ok?'':'none';if(ok)n++});
document.getElementById('cnt').textContent=n}
q.addEventListener('input',f);pr.addEventListener('change',f);
"""


def ago(iso: str | None, now: datetime) -> str:
    if not iso:
        return "recently"
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        return "recently"
    h = (now - dt).total_seconds() / 3600
    if h < 1:
        return "just now"
    if h < 24:
        return f"{int(h)}h ago"
    return f"{int(h // 24)}d ago"


def group_jobs(jobs: list[dict]) -> list[dict]:
    """Collapse the same role listed for several cities into one entry."""
    groups: OrderedDict[tuple, dict] = OrderedDict()
    for j in jobs:
        key = (norm(j["company"]), norm(j["title"]))
        g = groups.get(key)
        if g is None:
            g = groups[key] = {**j, "locations": [], "variants": []}
        g["variants"].append(j)
        for loc in [x.strip() for x in (j["location"] or "").split(";") if x.strip()] or ["Location not listed"]:
            if loc not in g["locations"]:
                g["locations"].append(loc)
        g["priority"] = g["priority"] or j.get("priority", False)
        if (j.get("posted_at") or "") > (g.get("posted_at") or ""):
            g["posted_at"] = j["posted_at"]
    return list(groups.values())


def funnel_html(funnel: list[dict]) -> str:
    top = max(f["remaining"] for f in funnel) or 1
    rows = []
    for i, f in enumerate(funnel):
        w = max(2.0, 100 * math.log10(f["remaining"] + 1) / math.log10(top + 1)) if f["remaining"] else 1
        color = FUNNEL_COLORS[min(i, len(FUNNEL_COLORS) - 1)]
        drop = f"<span>&minus;{f['dropped']:,} dropped</span>" if f["dropped"] else ""
        ex = ""
        if f.get("examples"):
            items = "".join(f"<li>{e(x['company'])}: {e(x['title'])} <i>({e(x['location'])})</i></li>" for x in f["examples"])
            ex = f"<details class='ex'><summary>See examples of what was dropped here</summary><ul>{items}</ul></details>"
        rows.append(
            f"<div class='frow'><div class='fname'>{i + 1}. {e(f['label'])}<div class='fwhy'>{e(f['why'])}</div></div>"
            f"<div class='bar'><i style='width:{w:.1f}%;background:{color}'></i></div>"
            f"<div class='fnum'><b>{f['remaining']:,}</b>{drop}</div>{ex}</div>")
    return "".join(rows)


def sources_html(collect: dict) -> str:
    cards = []
    for src in ("greenhouse", "lever", "ashby"):
        c = collect.get(src, {})
        fg, bg = SRC_COLORS[src]
        err = c.get("board_errors", 0)
        err_html = f"<dt>Companies that failed to load</dt><dd style='color:#c0362c'>{err}</dd>" if err else ""
        cards.append(
            f"<div class='scard' style='background:{bg};border-color:{fg}33'><h3 style='color:{fg}'>{SRC_NAMES[src]}</h3><dl>"
            f"<dt>Companies checked</dt><dd>{c.get('boards', 0):,}</dd>"
            f"<dt>Job postings found</dt><dd>{c.get('fetched', 0):,}</dd>"
            f"<dt>New to us this run</dt><dd>{c.get('new', 0):,}</dd>"
            f"<dt>Already seen before</dt><dd>{c.get('seen', 0):,}</dd>"
            f"<dt>Duplicates skipped</dt><dd>{c.get('dup_url', 0) + c.get('dup_key', 0):,}</dd>{err_html}</dl></div>")
    return f"<div class='src'>{''.join(cards)}</div>"


def ai_results(day: Path) -> dict[int, dict]:
    """By job id: fit from `score`, resume PDF and review flag from `tailor`. Empty if those were not run."""
    out: dict[int, dict] = {}
    if (day / "scored.json").exists():
        for j in json.loads((day / "scored.json").read_text(encoding="utf-8"))["jobs"]:
            out[j["id"]] = {"fit": j["score"]["fit"]}
    for jid, info in out.items():
        pdf = next((day / "resumes" / str(jid)).glob("*.pdf"), None)
        sel = day / "selections" / f"{jid}.json"
        if pdf and sel.exists():
            info["pdf"] = pdf.relative_to(day).as_posix()
            info["review"] = bool(json.loads(sel.read_text(encoding="utf-8")).get("needs_review"))
    return out


def queue_html(queue: list[dict]) -> str:
    if not queue:
        return ""
    chips = "".join(f"<span class='chip kw'>{e(q['keyword'])} &times;{q.get('seen_today', 0)}</span>" for q in queue[:20])
    return ("<section><h2>Keywords to confirm</h2><p class='sub'>Jobs asked for these and they are not in your bank. "
            "Answer them in <b>state/keyword_queue.yaml</b>, then run <b>uv run jobber keywords apply</b>. "
            f"Nothing unanswered goes on a resume.</p><div class='meta'>{chips}</div></section>")


def job_html(g: dict, rank: int, now: datetime, ai: dict) -> str:
    done = next((ai[v["id"]] for v in g["variants"] if v.get("id") in ai), {})
    fit = f"<span class='chip remote'>Fit {done['fit']}</span>" if "fit" in done else ""
    review = "<span class='chip'>Resume needs review</span>" if done.get("review") else ""
    resume = f"<a class='btn alt' href='{e(done['pdf'])}' target='_blank'>Resume PDF</a>" if done.get("pdf") else ""
    locs = "".join(
        f"<span class='chip {'remote' if 'remote' in l.lower() else 'loc'}'>{e(l)}</span>" for l in g["locations"][:8])
    more = f"<span class='chip'>+{len(g['locations']) - 8} more</span>" if len(g["locations"]) > 8 else ""
    kws = "".join(f"<span class='chip kw'>{e(k)}</span>" for k in g["keywords"][:6])
    star = "<span class='star'>&#9733; Watchlist</span>" if g["priority"] else ""
    multi = f"<span class='chip'>{len(g['variants'])} locations, one role</span>" if len(g["variants"]) > 1 else ""
    alt = ""
    if len(g["variants"]) > 1:
        alt = "".join(f"<a class='btn alt' href='{e(v['apply_url'])}' target='_blank'>Apply: {e((v['location'] or 'listing').split(',')[0])}</a>"
                      for v in g["variants"][1:4])
    search = f"{g['company']} {g['title']} {' '.join(g['locations'])} {' '.join(g['keywords'])}".lower()
    return (
        f"<div class='job{' prio' if g['priority'] else ''}' data-s='{e(search)}'><div class='rank'>{rank}</div><div>"
        f"<a class='jt' href='{e(g['url'])}' target='_blank'>{e(g['title'])}</a>"
        f"<div class='jco'>{e(g['company'])} {star}</div>"
        f"<div class='meta'>{src_pill(g['source'])}{fit}{review}<span>Posted {ago(g.get('posted_at'), now)}</span>{multi}</div>"
        f"<div class='meta'>{locs}{more}</div><div class='meta'>{kws}</div></div>"
        f"<div><a class='btn' href='{e(g['apply_url'])}' target='_blank'>Apply</a>{resume}{alt}</div></div>")


def run(con=None, date: str | None = None) -> str:
    con = con or db.connect()
    date = date or datetime.now().astimezone().date().isoformat()
    day = output_dir() / date
    fj = day / "filtered.json"
    if not fj.exists():
        raise SystemExit(f"No {fj}. Run `jobber filter` first.")
    data = json.loads(fj.read_text(encoding="utf-8"))
    last = con.execute("SELECT stats FROM runs WHERE step='collect' ORDER BY id DESC LIMIT 1").fetchone()
    collect = json.loads(last["stats"])["stats"] if last else {}
    now = datetime.now(timezone.utc)
    groups = group_jobs(data["jobs"])
    ai = ai_results(day)
    best = lambda g: max((ai.get(v.get("id"), {}).get("fit", -1) for v in g["variants"]), default=-1)
    groups.sort(key=lambda g: (not g["priority"], -best(g), g["rank"]))
    funnel = data.get("funnel") or []
    n_checked = data["counts"].get("open_unprocessed", 0)
    n_companies = sum(c.get("boards", 0) for c in collect.values())
    n_prio = sum(1 for g in groups if g["priority"])

    cards = (
        f"<div class='cards'>"
        f"<div class='card c1'><div class='n'>{len(groups)}</div><div class='l'>roles to review today ({len(data['jobs'])} listings; same role in several cities counts once)</div></div>"
        f"<div class='card c2'><div class='n'>{n_checked:,}</div><div class='l'>job postings checked</div></div>"
        f"<div class='card c3'><div class='n'>{n_companies}</div><div class='l'>companies searched</div></div>"
        f"<div class='card c4'><div class='n'>{n_prio}</div><div class='l'>from your watchlist</div></div></div>")
    help_box = (
        "<div class='help'><b>How to read this page.</b> Jobber reads the public job pages of the companies on your list, "
        "throws away everything that doesn't fit you, and lists what's left below. "
        "Further down, the <b>colored bars</b> show how many postings survived each step. Click <b>Apply</b> to open the company's own application form. "
        "Jobber never submits anything for you.</div>")
    sources = ("<section><h2>Where the jobs came from</h2>"
               "<p class='sub'>Most companies post their openings on a hosting service (Greenhouse, Lever or Ashby). "
               "Each company has its own public page on one of them, which we read automatically. "
               "A &quot;duplicate&quot; is the same job we already have under another link.</p>"
               f"{sources_html(collect)}</section>")
    fun = ("<section><h2>Why most jobs were dropped</h2>"
           "<p class='sub'>Each row is one filter. The bar is how many postings were left after it (the scale is compressed, "
           "so small numbers stay visible). The red number is how many that filter removed.</p>"
           f"{funnel_html(funnel)}</section>") if funnel else ""
    jobs = (
        "<section><h2>Jobs for you</h2><p class='sub'>Highlighted rows with a star are from your watchlist. "
        "Each row is one role; click the title to read the posting.</p>"
        "<div class='toolbar'><input type='text' id='q' placeholder='Search company, title, city or skill...'>"
        "<label><input type='checkbox' id='prio'> Watchlist only</label>"
        f"<span class='legend'>Showing <b id='cnt'>{len(groups)}</b> roles</span></div>"
        f"{''.join(job_html(g, i, now, ai) for i, g in enumerate(groups, 1))}</section>")
    doc = page(
        f"Jobber {date}",
        f"<header class='hero'><h1>Jobber: {date}</h1>"
        f"<p>New jobs from the last {data.get('max_age_hours', 48)} hours that match your search"
        f"{' and don&#39;t rule out visa sponsorship' if data.get('sponsorship') else ''}.</p></header>"
        f"{cards}{help_box}{queue_html(keywords.load_queue())}{jobs}{fun}{sources}"
        f"<p class='legend'>See also <a href='../companies.html'>all companies we search</a>.</p>", JS)
    out = day / "index.html"
    out.write_text(doc, encoding="utf-8")
    print(f"report: {out}")
    return str(out)
