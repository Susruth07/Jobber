from datetime import datetime, timedelta, timezone

from jobber import collect, db, filter as flt, report, search
from jobber.discover import harvest_urls, slug_candidates
from jobber.jd_clean import html_to_text



def test_collect_is_idempotent(tmp_root, fake_client):
    con = db.connect(tmp_root / "jobs.db")
    first = collect.run(con, fake_client, verbose=False)
    assert first["greenhouse"]["new"] == 5 and first["lever"]["new"] == 3 and first["ashby"]["new"] == 3
    second = collect.run(con, fake_client, verbose=False)
    assert sum(c.get("new", 0) for c in second.values()) == 0
    assert con.execute("SELECT count(*) FROM jobs").fetchone()[0] == 11


def test_cross_source_duplicate_is_skipped(tmp_root, fake_client):
    from jobber.models import Job
    con = db.connect(tmp_root / "jobs.db")
    now = db.utcnow()
    a = Job("greenhouse", "x", "Acme Inc.", "1", "Senior Software Engineer", "Austin, TX", "u1", "u1")
    b = Job("lever", "y", "Acme", "2", "Senior Software Engineer", "Austin TX", "u2", "u2")
    assert db.upsert(con, a, now) == "new"
    assert db.upsert(con, b, now) == "dup_key"


def test_filter_funnel(tmp_root, fake_client):
    con = db.connect(tmp_root / "jobs.db")
    collect.run(con, fake_client, verbose=False)
    now = datetime.now(timezone.utc)
    # fixtures carry fixed dates; make the "recent" ones 1 hour old, keep the October one stale
    recent = (now - timedelta(hours=1)).isoformat(timespec="seconds")
    con.execute("UPDATE jobs SET posted_at=? WHERE posted_at >= '2025-12-01' AND posted_at NOT LIKE '%-10-%'", (recent,))
    out = flt.run(con, now=now, verbose=False)
    titles = {(j["company"], j["title"]) for j in out}
    assert ("Acme", "Senior Software Engineer, Payments") in titles      # Austin, fresh
    assert ("Beta", "Software Engineer II") in titles                     # remote
    assert ("Gamma", "Senior Software Engineer, Backend") in titles       # SF + Remote (US)
    assert ("Gamma", "Senior Software Engineer, Payments") in titles
    assert ("Acme", "Engineering Manager") not in titles                  # title
    assert ("Acme", "Software Engineer") not in titles                    # London
    assert ("Acme", "Software Engineer, Platform") not in titles          # no sponsorship
    assert ("Acme", "Backend Engineer") not in titles                     # posted in October
    assert ("Beta", "Software Engineer Intern") not in titles
    assert ("Beta", "Senior Software Engineer") not in titles             # Toronto
    assert ("Gamma", "Software Engineer") not in titles                   # Remote - Canada
    assert len(out) == 4
    report.run(con)


def test_html_cleaning():
    t = html_to_text("&lt;p&gt;Go &amp;amp; Kafka&lt;/p&gt;&lt;p&gt;We are an equal opportunity employer.&lt;/p&gt;")
    assert "Go & Kafka" in t


def test_location_rules(tmp_root):
    r = search.rules()
    ok = lambda loc, wp="": flt.location_ok(loc, wp, r)
    assert ok("Austin, TX") and ok("Remote") and ok("Remote - US") and ok("San Francisco, CA; London, UK")
    assert not ok("London, UK") and not ok("Remote - Canada") and not ok("Bengaluru, India") and not ok("Toronto, ON")
    for loc in ("Albuquerque, New Mexico", "Dublin, OH", "Vancouver, WA", "Ontario, CA"):
        assert ok(loc), loc
    for loc in ("Gurugram, IN", "Noida, IN", "Hamburg, DE", "Vancouver, BC", "Mexico City"):
        assert not ok(loc), loc


def test_slug_helpers():
    assert slug_candidates("Cockroach Labs")[0] == "cockroach"
    assert "applied" not in slug_candidates("Applied Materials", extended=True)
    assert slug_candidates("Anysphere (Cursor)", ["anysphere"])[0] == "anysphere"
    found = harvest_urls("see https://boards.greenhouse.io/stripe/jobs/1 and https://jobs.lever.co/plaid/abc "
                         "and https://jobs.ashbyhq.com/ramp/xyz")
    assert found == [("greenhouse", "stripe"), ("lever", "plaid"), ("ashby", "ramp")]


def test_title_scope(tmp_root):
    r = search.rules()
    for t in ["Member of Technical Staff (AI Software Engineer)", "Site Reliability Engineer", "Software Systems Engineer",
              "Machine Learning Engineer L2", "Senior AI Engineer", "Senior Software Engineer, Payments"]:
        assert search.title_ok(t, r), t
    for t in ["Staff Software Engineer", "Principal Member of Technical Staff", "Engineering Manager, SRE",
              "Software Engineer Intern", "Data Analyst"]:
        assert not search.title_ok(t, r), t


def test_sponsorship_phrases(tmp_root):
    import re
    pats = search.rules()["exclude_phrases"]
    bad = lambda t: any(re.search(p, t) for p in pats)
    for t in ["may not be able to support future H-1B sponsorship at this time", "not eligible for visa sponsorship",
              "sponsorship is not available", "We do not offer visa sponsorship", "We can't sponsor",
              "must be a U.S. citizen", "U.S. Persons as defined by ITAR",
              "We do not provide visa sponsorship", "unable to offer visa sponsorship",
              "We cannot provide immigration sponsorship", "This role does not offer work visa sponsorship",
              "Secret clearance is required", "Active clearance required",
              "We don't sponsor visas", "This role doesn’t offer visa sponsorship"]:
        assert bad(t), t
    for t in ["We offer visa sponsorship", "We will sponsor H-1B for qualified candidates", "Sponsorship available",
              "We do offer visa sponsorship", "Background check clearance is required",
              "controlled under U.S. export laws without sponsorship for an export license"]:
        assert not bad(t), t


def test_watchlist_bypasses_cap_and_is_flagged(tmp_root, fake_client):
    from jobber import watchlist
    (tmp_root / "watchlist.yaml").write_text("companies:\n  - {name: Gamma}\n", encoding="utf-8")
    con = db.connect(tmp_root / "jobs.db")
    collect.run(con, fake_client, verbose=False)
    now = datetime.now(timezone.utc)
    recent = (now - timedelta(hours=1)).isoformat(timespec="seconds")
    con.execute("UPDATE jobs SET posted_at=? WHERE posted_at >= '2025-12-01' AND posted_at NOT LIKE '%-10-%'", (recent,))
    # two applications to Gamma in the last 30 days would normally trigger the cap
    con.execute("UPDATE jobs SET status='applied', applied_at=? WHERE company='Gamma' AND ext_id IN ('g-2')", (recent,))
    con.execute("INSERT INTO jobs (source,board,ext_id,company,title,location,url,dedup_key,first_seen_at,last_seen_at,status,applied_at)"
                " VALUES ('ashby','gamma','x9','Gamma','Other','US','u9','k9',?,?, 'applied', ?)", (recent, recent, recent))
    out = flt.run(con, now=now, verbose=False)
    gamma = [j for j in out if j["company"] == "Gamma"]
    assert gamma and all(j["priority"] for j in gamma)
    assert not any(j["priority"] for j in out if j["company"] != "Gamma")


def test_report_groups_multi_city_roles(tmp_root):
    from jobber.report import group_jobs
    base = {"company": "Brex", "title": "Senior Software Engineer", "source": "greenhouse", "keywords": [], "priority": False,
            "url": "u", "apply_url": "a", "posted_at": None, "rank": 1}
    g = group_jobs([{**base, "location": "New York"}, {**base, "location": "Seattle; Austin", "rank": 2}])
    assert len(g) == 1 and g[0]["locations"] == ["New York", "Seattle", "Austin"] and len(g[0]["variants"]) == 2


def test_report_and_companies_pages_render(tmp_root, fake_client):
    from jobber import companies
    (tmp_root / "seed_companies.yaml").write_text(
        "companies:\n  # Fintech\n  - {name: Acme, slugs: [acme]}\n  - {name: Nowhere, slugs: [nowhere]}\n", encoding="utf-8")
    con = db.connect(tmp_root / "jobs.db")
    collect.run(con, fake_client, verbose=False)
    flt.run(con, verbose=False)
    path = report.run(con)
    html_text = open(path, encoding="utf-8").read()
    assert "Why most jobs were dropped" in html_text and "Where the jobs came from" in html_text
    c = open(companies.run(con), encoding="utf-8").read()
    assert "Acme" in c and "Not found" in c
