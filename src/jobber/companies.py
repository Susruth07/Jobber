"""output/companies.html: every seed company, found or not, and which job board it uses."""
from __future__ import annotations

from datetime import datetime

from jobber import db, watchlist
from jobber.config import load_yaml, output_dir, shared_file
from jobber.discover import load_seed
from jobber.models import norm
from jobber.ui import e, page, src_pill

# Companies we already know publish on their own career site or a different system (verified in the
# Phase 1 test run, or well known). Everything else not found is "not found under the names we tried".
OWN_SITE = {"netflix", "tesla", "atlassian", "hubspot", "crowdstrike"}


def seed_with_sections() -> list[tuple[str, str]]:
    """(name, section) in file order. Sections are the indented "# Heading" comments."""
    names = [n for n, _ in load_seed()]
    out, section = [], "Other"
    for ln in shared_file("seed_companies.yaml").read_text(encoding="utf-8").splitlines():
        text = ln.strip()
        if ln[:1].isspace() and text.startswith("# "):
            section = text[2:].strip()
        elif len(out) < len(names) and not text.startswith("#") and names[len(out)] in ln:
            out.append((names[len(out)], section))
    return out + [(n, "Other") for n in names[len(out):]]


def run(con=None) -> str:
    con = con or db.connect()
    comp = load_yaml("companies.yaml", {}) or {}
    found = {}
    for src in ("greenhouse", "lever", "ashby"):
        for ent in comp.get(src) or []:
            if isinstance(ent, dict):
                found[norm(ent["name"])] = (src, ent["slug"], ent.get("jobs_at_discovery"))
    open_counts = {norm(r["company"]): r["n"] for r in con.execute(
        "SELECT company, count(*) n FROM jobs WHERE closed_at IS NULL GROUP BY company")}
    wl = watchlist.keys()
    rows, n_found = [], 0
    seed = seed_with_sections()
    for name, section in seed:
        k = norm(name)
        hit = found.get(k)
        star = "<span class='star'>&#9733;</span> " if k in wl else ""
        if hit:
            n_found += 1
            status = "<span class='ok'>Found</span>"
            board = f"{src_pill(hit[0])} <span class='chip'>{e(hit[1])}</span>"
            jobs = f"{open_counts.get(k, hit[2] or 0):,}"
            note = ""
        else:
            status = "<span class='no'>Not found</span>"
            board = "&mdash;"
            jobs = "&mdash;"
            note = ("Publishes on its own career site or another hiring system; needs a custom collector."
                    if k in OWN_SITE else "Not on Greenhouse, Lever or Ashby under any name we tried; may use another system.")
        rows.append(f"<tr><td>{star}<b>{e(name)}</b></td><td>{e(section)}</td><td>{status}</td>"
                    f"<td>{board}</td><td>{jobs}</td><td>{note}</td></tr>")
    body = (
        f"<header class='hero'><h1>Companies Jobber searches</h1>"
        f"<p>{n_found} of {len(seed)} companies on the seed list have a job board we can read automatically. "
        f"Generated {datetime.now().astimezone().strftime('%Y-%m-%d')}.</p></header>"
        "<div class='help'><b>What is a &quot;board&quot;?</b> Most companies post their openings on a hiring service (Greenhouse, Lever, Ashby). "
        "If a company is <b>Found</b>, we read its jobs every morning. <b>Not found</b> means we couldn't locate it on those three services. "
        "This starter list was not checked against any visa-sponsorship data. To change it, copy "
        "<code>defaults/seed_companies.yaml</code> into your user folder and edit the copy. A star means the company is on your watchlist.</div>"
        "<section><table class='t'><tr><th>Company</th><th>Type</th><th>Status</th><th>Job board</th><th>Open postings</th><th>Note</th></tr>"
        f"{''.join(rows)}</table></section>")
    out = output_dir() / "companies.html"
    out.write_text(page("Jobber companies", body), encoding="utf-8")
    print(f"companies: {out}")
    return str(out)
