"""Priority watchlist: companies that are always collected, never dropped by the per-company cap,
never cut by the top-N limit, and highlighted in the report. Edit watchlist.yaml in the user folder."""
from __future__ import annotations

from jobber.config import load_yaml, save_yaml
from jobber.models import norm


def load() -> list[dict]:
    data = load_yaml("watchlist.yaml", {}) or {}
    out = []
    for e in data.get("companies") or []:
        if isinstance(e, str):
            out.append({"name": e})
        elif isinstance(e, dict) and e.get("name"):
            out.append(e)
    return out


def keys() -> set[str]:
    ks = set()
    for e in load():
        ks.add(norm(e["name"]))
        for s in e.get("slugs") or []:
            ks.add(norm(s))
    return ks


def is_priority(company: str, board: str, ks: set[str]) -> bool:
    return norm(company) in ks or norm(board) in ks


def add(names: list[str]) -> list[str]:
    data = load_yaml("watchlist.yaml", {}) or {}
    lst = data.get("companies") or []
    have = {norm(e if isinstance(e, str) else e["name"]) for e in lst}
    added = []
    for n in names:
        if norm(n) not in have:
            lst.append({"name": n})
            added.append(n)
    data["companies"] = lst
    save_yaml("watchlist.yaml", data)
    return added
