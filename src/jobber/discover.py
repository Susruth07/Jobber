"""Company name -> ATS board detection (Greenhouse / Lever / Ashby)."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from jobber.config import load_yaml, save_yaml, state_dir
from jobber.http import PoliteClient
from jobber.models import norm
from jobber.sources import SOURCES

URL_RX = re.compile(r"(?:boards(?:-api)?\.greenhouse\.io/(?:v1/boards/)?|job-boards\.greenhouse\.io/)([A-Za-z0-9_-]+)"
                    r"|jobs\.lever\.co/([A-Za-z0-9_.-]+)|jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)")


def slug_candidates(name: str, hints: list[str] | None = None, extended: bool = False) -> list[str]:
    base = re.sub(r"\(.*?\)", "", name).strip()
    base = re.sub(r"(?i)\b(inc|llc|ltd|corp|corporation|technologies|technology|labs?|hq|co)\b\.?", "", base).strip()
    words = re.findall(r"[A-Za-z0-9]+", base)
    joined = "".join(words).lower()
    out = list(hints or [])
    out += [joined, "-".join(w.lower() for w in words), joined + "hq", joined + "inc", joined + "labs",
            "".join(re.findall(r"[A-Za-z0-9]+", name)).lower()]
    if extended:
        first = words[0].lower() if words else ""
        for suf in ("ai", "io", "app", "co", "inc", "careers", "jobs", "technologies", "software", "systems", "group"):
            out.append(joined + suf)
            out.append(joined + "-" + suf)
        out += [first, first + "hq", "get" + joined, "try" + joined, "join" + joined, joined + "1", joined + "2"]
    seen, res = set(), []
    for s in out:
        if s and s not in seen:
            seen.add(s)
            res.append(s)
    return res[:30] if extended else res[:4]


def _existing() -> dict[str, set[str]]:
    data = load_yaml("companies.yaml", {}) or {}
    return {src: {(e["slug"] if isinstance(e, dict) else e).lower() for e in data.get(src) or []} for src in SOURCES}


def add_company(src: str, slug: str, name: str, jobs: int | None = None) -> bool:
    data = load_yaml("companies.yaml", {}) or {}
    lst = data.setdefault(src, []) or []
    data[src] = lst
    if any((e["slug"] if isinstance(e, dict) else e).lower() == slug.lower() for e in lst):
        return False
    entry = {"name": name, "slug": slug}
    if jobs is not None:
        entry["jobs_at_discovery"] = jobs
    lst.append(entry)
    save_yaml("companies.yaml", data)
    return True


def discover(names: list[tuple[str, list[str]]], client=None, verbose=True, extended: bool = False) -> dict:
    """names: [(company name, slug hints)]. Probes each ATS host in its own thread."""
    client = client or PoliteClient(cache_ttl=7 * 86400)
    have = _existing()
    found: dict[str, tuple[str, str, int]] = {}

    def probe_host(src):
        mod = SOURCES[src]
        hits = {}
        for name, hints in names:
            for slug in slug_candidates(name, hints, extended):
                if slug.lower() in have[src]:
                    hits[name] = (slug, -1)
                    break
                n = mod.probe(client, slug)
                if n is not None:
                    hits[name] = (slug, n)
                    break
        return src, hits

    with ThreadPoolExecutor(max_workers=len(SOURCES)) as ex:
        results = list(ex.map(probe_host, SOURCES))

    added = 0
    for src, hits in results:
        for name, (slug, n) in hits.items():
            # prefer the board with the most jobs if a name hits on several ATSs
            if name not in found or n > found[name][2]:
                found[name] = (src, slug, n)
    for name, (src, slug, n) in found.items():
        if n >= 0 and add_company(src, slug, name, n):
            added += 1
    missing = [n for n, _ in names if n not in found]
    if verbose:
        print(f"discover: {len(found)}/{len(names)} companies found on Greenhouse/Lever/Ashby, {added} added")
        for name, (src, slug, n) in sorted(found.items()):
            print(f"  {name:<28} {src:<10} {slug:<24} {'(already listed)' if n < 0 else f'{n} open jobs'}")
        if missing:
            print(f"  not found ({len(missing)}): " + ", ".join(missing))
        (state_dir() / "discover_missing.txt").write_text("\n".join(missing), encoding="utf-8")
    return {"found": found, "missing": missing, "added": added}


def harvest_urls(text: str) -> list[tuple[str, str]]:
    """Find ATS slugs in any text (emails, pages). Returns [(source, slug)]."""
    out = []
    for gh, lv, ab in URL_RX.findall(text or ""):
        if gh and gh not in ("embed", "v1"):
            out.append(("greenhouse", gh))
        if lv:
            out.append(("lever", lv))
        if ab:
            out.append(("ashby", ab))
    return out


def missing_names() -> list[tuple[str, list[str]]]:
    """Seed companies with no board in companies.yaml yet (for `discover --retry-missing`)."""
    have = set()
    data = load_yaml("companies.yaml", {}) or {}
    for src in SOURCES:
        for e in data.get(src) or []:
            have.add(norm((e.get("name") if isinstance(e, dict) else e) or ""))
    return [(n, h) for n, h in load_seed() if norm(n) not in have]


def load_seed() -> list[tuple[str, list[str]]]:
    seed = load_yaml("seed_companies.yaml", {}) or {}
    out = []
    for e in seed.get("companies") or []:
        if isinstance(e, str):
            out.append((e, []))
        else:
            out.append((e["name"], list(e.get("slugs") or [])))
    return out
