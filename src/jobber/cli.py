"""Jobber command line."""
from __future__ import annotations

import argparse
import os
import sys

LATER = {"apply": "4", "mark": "4", "retailor": "2b"}


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="jobber")
    p.add_argument("--user", help="folder with this person's settings and data (default: user/)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="ask questions and create your settings files")
    sub.add_parser("doctor", help="check what is set up and what is missing")
    sub.add_parser("collect", help="fetch all boards in user/companies.yaml")
    sub.add_parser("filter", help="title/location/freshness/phrase filters + keyword pre-score")
    r = sub.add_parser("report", help="write output/<date>/index.html")
    r.add_argument("--date")
    sub.add_parser("daily", help="collect + filter + report (Phase 1 pipeline)")
    d = sub.add_parser("discover", help="find ATS boards for company names")
    d.add_argument("names", nargs="*", help="company names; default: defaults/seed_companies.yaml")
    d.add_argument("--retry-missing", action="store_true",
                   help="only seed companies not found yet, trying many more board-name spellings")
    h = sub.add_parser("harvest", help="add ATS boards found in URLs inside a text file")
    h.add_argument("file")
    sub.add_parser("companies", help="write output/companies.html (found / not found)")
    w = sub.add_parser("watchlist", help="priority companies: list | add NAME...")
    w.add_argument("action", choices=["list", "add"])
    w.add_argument("names", nargs="*")
    s = sub.add_parser("stats", help="counts in the database")
    rd = sub.add_parser("render", help="make a resume PDF from a preset in resume.yaml")
    rd.add_argument("--preset", default="backend", help="backend | fullstack | platform")
    sc = sub.add_parser("score", help="AI reads the filtered jobs: fit and requirements (needs the Claude program)")
    sc.add_argument("--limit", type=int, help="only the first N jobs (for a trial)")
    sc.add_argument("--date")
    tl = sub.add_parser("tailor", help="AI picks bullets from your bank for each scored job and makes the PDFs")
    tl.add_argument("--limit", type=int, help="best N jobs of the day (default: 15, set in settings.yaml)")
    tl.add_argument("--date")
    tl.add_argument("--force", action="store_true", help="redo jobs that already have a selection")
    kw = sub.add_parser("keywords", help="skills jobs ask for that you have not confirmed: list | apply")
    kw.add_argument("action", nargs="?", default="list", choices=["list", "apply"])
    kw.add_argument("--date")
    for name in LATER:
        sub.add_parser(name, help=f"Phase {LATER[name]}")
    args = p.parse_args(argv)
    if args.user:
        os.environ["JOBBER_USER_DIR"] = os.path.abspath(args.user)
    if args.command in ("init", "doctor"):
        from jobber import onboarding
        return onboarding.init() if args.command == "init" else onboarding.doctor()

    if args.command in LATER:
        print(f"jobber {args.command}: not implemented yet (Phase {LATER[args.command]})")
        return 0
    from jobber import collect, db, discover, filter as flt, report
    if args.command == "score":
        from jobber import llm, score
        try:
            score.run(args.date, args.limit)
        except llm.LLMError as e:
            print(f"score: {e}")
            return 1
    elif args.command == "tailor":
        from jobber import llm, tailor
        try:
            tailor.run(args.date, args.limit, args.force)
        except llm.LLMError as e:
            print(f"tailor: {e}")
            return 1
    elif args.command == "keywords":
        from jobber import keywords
        keywords.apply(args.date) if args.action == "apply" else keywords.show()
    elif args.command == "render":
        from jobber import render
        render.run(args.preset)
    elif args.command == "collect":
        collect.run()
    elif args.command == "filter":
        flt.run()
    elif args.command == "report":
        report.run(date=args.date)
    elif args.command == "daily":
        con = db.connect()
        collect.run(con)
        flt.run(con)
        report.run(con)
        from jobber import companies
        companies.run(con)
    elif args.command == "companies":
        from jobber import companies
        companies.run()
    elif args.command == "watchlist":
        from jobber import watchlist
        if args.action == "add":
            added = watchlist.add(args.names)
            print(f"watchlist: added {added or 'nothing new'}")
            if added:
                discover.discover([(n, []) for n in added], extended=True)
        for e_ in watchlist.load():
            print(f"  * {e_['name']}")
    elif args.command == "discover":
        if args.retry_missing:
            names = discover.missing_names()
        else:
            names = [(n, []) for n in args.names] if args.names else discover.load_seed()

        if not names:
            print("No names given and defaults/seed_companies.yaml is empty.")
            return 1
        discover.discover(names, extended=args.retry_missing)
    elif args.command == "harvest":
        from pathlib import Path
        found = discover.harvest_urls(Path(args.file).read_text(encoding="utf-8", errors="replace"))
        n = sum(discover.add_company(src, slug, slug) for src, slug in dict.fromkeys(found))
        print(f"harvest: {len(set(found))} boards seen, {n} added")
    elif args.command == "stats":
        con = db.connect()
        for row in con.execute("SELECT source, count(*) n, sum(closed_at IS NULL) open FROM jobs GROUP BY 1"):
            print(f"  {row['source']:<11} total={row['n']}  open={row['open']}")
        for row in con.execute("SELECT filter_reason, count(*) n FROM jobs WHERE filtered_on IS NOT NULL "
                               "GROUP BY 1 ORDER BY 2 DESC"):
            print(f"  {row['filter_reason'] or '-':<17} {row['n']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
