"""The same code must give a different person different results, purely from their files."""
import re
import shutil

from conftest import REPO
from jobber import filter as flt, onboarding, search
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
    from jobber.http import PoliteClient
    (tmp_path / "settings.yaml").write_text("fetch: {min_seconds_per_host: 0}\n", encoding="utf-8")
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path))
    assert PoliteClient().min_interval == 1.0 and config()["llm"]["backend"] == "claude_cli"


def test_shipped_company_list_is_complete(tmp_path, monkeypatch):
    from jobber import companies, discover
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path))
    assert len(discover.load_seed()) > 200 and len(companies.seed_with_sections()) == len(discover.load_seed())
