import json
import shutil
from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"
REPO = Path(__file__).resolve().parents[1]


class FakeClient:
    """Serves fixture JSON instead of hitting the network."""
    def __init__(self, routes):
        self.routes = routes
        self.requests_made = 0

    def get_json(self, url, use_cache=True):
        self.requests_made += 1
        for key, fname in self.routes.items():
            if key in url:
                return 200, json.loads((FIX / fname).read_text(encoding="utf-8"))
        return 404, None


@pytest.fixture
def tmp_root(tmp_path, monkeypatch):
    """A throwaway user folder: the default software search, for someone who needs sponsorship."""
    shutil.copy(REPO / "defaults" / "roles" / "software" / "search.yaml", tmp_path / "search.yaml")
    (tmp_path / "profile.yaml").write_text('answers:\n  require_sponsorship: "Yes"\n', encoding="utf-8")
    (tmp_path / "companies.yaml").write_text(
        "greenhouse:\n  - {name: Acme, slug: acme}\nlever:\n  - {name: Beta, slug: beta}\n"
        "ashby:\n  - {name: Gamma, slug: gamma}\n", encoding="utf-8")
    monkeypatch.setenv("JOBBER_USER_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture
def fake_client():
    return FakeClient({"boards/acme/": "greenhouse_acme.json", "postings/beta": "lever_beta.json",
                       "job-board/gamma": "ashby_gamma.json"})
