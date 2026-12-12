"""The same code must give a different person different results, purely from their files."""
import re
import shutil
from types import SimpleNamespace

from conftest import REPO
from jobber import companies, db, discover, filter as flt, http, onboarding, search
from jobber.models import Job
from jobber.config import config, read_yaml


def test_second_person(tmp_path, monkeypatch):
    for f in ("profile.yaml", "search.yaml"):
        shutil.copy(REPO / "examples" / f, tmp_path / f)
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path))
    r = search.rules()
    assert search.title_ok("Senior Front-End Developer", r) and not search.title_ok("Backend Engineer", r)
    assert flt.location_ok("Chicago, IL", "", r) and flt.location_ok("Boulder, CO", "", r)
    assert not flt.location_ok("Seattle, WA", "", r) and not flt.location_ok("Remote - US", "remote", r)
    bad = lambda t: any(re.search(p, t) for p in r["exclude_phrases"])
    assert not bad("We cannot sponsor visas. Must be a U.S. citizen with a security clearance.")
    assert bad("There is an unpaid   trial week.")
    assert not any(re.search(p, "contract") for p in r["bad_types"])
    why = " ".join(w for _, _, w in flt.funnel_steps(r))
    assert "72 hours" in why and "sponsor" not in why


def test_init_writes_a_working_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path / "me"))

    def ask(q):
        if q.startswith(("Are you authorized", "Are you a US citizen")):
            return "y"
        if q.startswith(("Will you now", "Are you willing")):
            return "n"
        return ""                                   # accept every default

    assert onboarding.init(ask=ask) == 0
    answers = read_yaml(tmp_path / "me" / "profile.yaml")["answers"]
    assert answers["require_sponsorship"] == "No" and answers["us_citizen"] == "Yes"
    assert search.rules()["sponsorship"] is False
    assert onboarding.doctor() == 0
    # running it again keeps what is there
    (tmp_path / "me" / "search.yaml").write_text("titles: {include: [Data Engineer]}\n", encoding="utf-8")
    onboarding.init(ask=ask)
    assert [t for t, _ in search.rules()["titles_include"]] == ["Data Engineer"]


def test_request_rate_cannot_be_lowered(tmp_path, monkeypatch):
    (tmp_path / "settings.yaml").write_text("fetch: {min_seconds_per_host: 0}\n", encoding="utf-8")
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path))
    assert http.PoliteClient().min_interval == 1.0 and config()["llm"]["backend"] == "claude_cli"


def test_shipped_company_list_is_complete(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path))
    assert len(discover.load_seed()) > 200 and len(companies.seed_with_sections()) == len(discover.load_seed())


def test_reposted_job_is_not_treated_as_duplicate(tmp_path):
    con = db.connect(tmp_path / "jobs.db")
    job = lambda i: Job("lever", "x", "Acme", i, "Software Engineer", "Austin, TX", "u" + i, "u" + i)
    now = db.utcnow()
    assert db.upsert(con, job("1"), now) == "new" and db.upsert(con, job("2"), now) == "dup_key"
    db.mark_closed(con, "lever", "x", set(), now)
    assert db.upsert(con, job("2"), now) == "new"


def test_retry_after_given_as_a_date(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path))
    waits = []
    monkeypatch.setattr(http.time, "sleep", waits.append)
    client = http.PoliteClient()
    client.client.get = lambda url: SimpleNamespace(status_code=429, headers={"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})
    assert client._fetch("https://example.test") == (0, None) and waits == [3, 6, 9]


def test_companies_page_reads_every_entry_style(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path))
    (tmp_path / "seed_companies.yaml").write_text(
        "companies:\n  # Tools\n  - {name: Acme, slugs: [acme]}\n  - {name: Beta}\n  - Gamma Labs  # note\n", encoding="utf-8")
    assert companies.seed_with_sections() == [("Acme", "Tools"), ("Beta", "Tools"), ("Gamma Labs", "Tools")]


def test_init_looks_up_watchlist_and_doctor_accepts_unquoted_no(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path))
    looked_up = []
    monkeypatch.setattr(discover, "discover", lambda names, **kw: looked_up.extend(n for n, _ in names))

    def ask(q):
        if q.startswith("Companies you most want"):
            return "Acme, Beta"
        return "n" if "(y/n): " in q else ""

    onboarding.init(ask=ask)
    assert looked_up == ["Acme", "Beta"]
    (tmp_path / "profile.yaml").write_text(
        "name: A\nemail: a@example.com\nanswers: {require_sponsorship: No, us_citizen: No}\n", encoding="utf-8")
    capsys.readouterr()
    onboarding.doctor()
    assert "has no value" not in capsys.readouterr().out
