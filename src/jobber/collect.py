"""[1] collect: pull every board in user/companies.yaml into SQLite."""
from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from jobber import db
from jobber.config import load_yaml
from jobber.http import PoliteClient
from jobber.sources import SOURCES


def boards() -> list[tuple[str, str, str]]:
    """(source, slug, company) from companies.yaml."""
    data = load_yaml("companies.yaml", {}) or {}
    out = []
    for src in SOURCES:
        for e in data.get(src) or []:
            if isinstance(e, str):
                out.append((src, e, e))
            elif isinstance(e, dict) and e.get("slug") and e.get("active", True):
                out.append((src, e["slug"], e.get("name") or e["slug"]))
    return out


def run(con=None, client=None, verbose=True) -> dict:
    con = con or db.connect()
    client = client or PoliteClient(cache_ttl=1800)
    now = db.utcnow()
    todo = boards()
    if not todo:
        print("No companies in user/companies.yaml. Run `jobber discover` first.")
        return {}

    def fetch_one(item):
        src, slug, company = item
        try:
            return item, SOURCES[src].fetch(client, slug, company)
        except Exception as exc:          # unexpected data from one board: count it as failed, keep the rest
            print(f"  {src}:{slug} failed: {type(exc).__name__}")
            return item, None

    # one worker per ATS host, so each host still sees <= 1 request/second
    by_src: dict[str, list] = {}
    for t in todo:
        by_src.setdefault(t[0], []).append(t)
    results = []
    with ThreadPoolExecutor(max_workers=len(by_src)) as ex:
        futs = [ex.submit(lambda items: [fetch_one(i) for i in items], items) for items in by_src.values()]
        for f in futs:
            results.extend(f.result())

    stats: dict[str, Counter] = {s: Counter() for s in SOURCES}
    failed = []
    for (src, slug, company), jobs in results:
        c = stats[src]
        if jobs is None:
            c["board_errors"] += 1
            failed.append(f"{src}:{slug}")
            continue
        c["boards"] += 1
        for j in jobs:
            c["fetched"] += 1
            c[db.upsert(con, j, now)] += 1
        c["closed"] += db.mark_closed(con, src, slug, {j.ext_id for j in jobs}, now)
    con.commit()
    out = {s: dict(c) for s, c in stats.items()}
    if verbose:
        print("collect:")
        for s, c in stats.items():
            print(f"  {s:<11} boards={c['boards']:>3}  fetched={c['fetched']:>5}  new={c['new']:>4}  "
                  f"already_seen={c['seen']:>5}  duplicates={c['dup_url'] + c['dup_key']:>3}  "
                  f"closed={c['closed']:>3}  board_errors={c['board_errors']}")
        tot_new = sum(c["new"] for c in stats.values())
        print(f"  total new: {tot_new}   http requests: {client.requests_made}")
        if failed:
            print("  boards that failed: " + ", ".join(failed[:20]) + (" ..." if len(failed) > 20 else ""))
    db.log_run(con, "collect", {"stats": out, "failed": failed})
    return out
