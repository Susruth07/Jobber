"""Turn one person's plain-word search settings into the patterns the filter uses."""
from __future__ import annotations

import re

from jobber.config import DEFAULTS, read_yaml, user_dir

TYPE_PATTERNS = {"intern": r"intern", "contract": r"contract|freelance", "part-time": r"part[- ]?time",
                 "temporary": r"temporary|temp\b|seasonal", "full-time": r"full[- ]?time"}


def phrase_re(phrase: str) -> str:
    """'Full Stack' matches Full Stack, Full-Stack and Fullstack, as whole words."""
    body = r"[\s\-]*".join(re.escape(w) for w in re.split(r"[\s\-]+", str(phrase).strip()) if w)
    return rf"(?i)(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])"


def place_re(place: str) -> str:
    """A two-letter place is a state code; anything else is matched as words."""
    p = str(place).strip()
    return rf",\s*{p}\b" if re.fullmatch(r"[A-Z]{2}", p) else phrase_re(p)


def yes(value, default):
    """Only a clear yes or no counts; anything else ("not sure", "N/A", blank) gives the default."""
    s = str(value if value is not None else "").strip().lower()
    if s in ("y", "yes", "true"):
        return True
    if s in ("n", "no", "false"):
        return False
    return default


def as_list(value) -> list:
    """`include: Software Engineer` means a list of one, not a list of letters."""
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def rules() -> dict:
    search = read_yaml(user_dir() / "search.yaml")
    if not search:
        raise SystemExit(f"No {user_dir() / 'search.yaml'}. Run `jobber init` first.")
    answers = (read_yaml(user_dir() / "profile.yaml", {}) or {}).get("answers") or {}
    # an unanswered question counts as needing sponsorship / not being a citizen
    sponsorship = yes(answers.get("require_sponsorship"), True)
    citizen = yes(answers.get("us_citizen"), False)
    clearance = bool(search.get("drop_clearance_jobs", True))

    loc = search.get("locations") or {}
    country_file = DEFAULTS / "locations" / f"{loc.get('country', 'us')}.yaml"
    country = read_yaml(country_file)
    if not country:
        raise SystemExit(f"No location list for country '{loc.get('country')}' ({country_file}).")
    anywhere, remote = bool(loc.get("anywhere", True)), bool(loc.get("remote", True))
    include = list(country["include"]) if anywhere else [place_re(p) for p in as_list(loc.get("places"))]
    if remote:
        include.append(r"(?i)remote")

    groups = read_yaml(DEFAULTS / "dealbreakers.yaml", {})
    phrases = []
    if sponsorship:
        phrases += groups["needs_sponsorship"]
    if not citizen:
        phrases += groups["not_us_citizen"]
    if clearance:
        phrases += groups["clearance"]
    for p in as_list(search.get("extra_dealbreakers")):
        phrases.append("(?i)" + r"\s+".join(re.escape(w) for w in str(p).split()))

    wanted = set(as_list(search.get("job_types")) or ["full-time"])
    titles = search.get("titles") or {}
    return {
        "titles_include": [(str(t), phrase_re(t)) for t in as_list(titles.get("include"))],
        "titles_exclude": [(str(t), phrase_re(t)) for t in as_list(titles.get("exclude"))],
        "locations_include": include,
        "locations_exclude": list(country.get("elsewhere") or []),
        "remote": remote, "anywhere": anywhere, "places": as_list(loc.get("places")),
        "country_name": country.get("name", ""),
        "bad_types": [p for name, p in TYPE_PATTERNS.items() if name not in wanted],
        "exclude_phrases": phrases,
        "sponsorship": sponsorship, "citizen": citizen, "clearance": clearance,
        "limits": search.get("limits") or {},
        "role_pack": search.get("role_pack", "software"),
    }


def title_ok(title: str, r: dict) -> bool:
    title = title or ""
    if not any(re.search(rx, title) for _, rx in r["titles_include"]):
        return False
    for word, rx in r["titles_exclude"]:
        # a wanted title may contain an excluded word ("Member of Technical Staff" vs "staff")
        rest = title
        for wanted, wanted_rx in r["titles_include"]:
            if re.search(rx, wanted):
                rest = re.sub(wanted_rx, " ", rest)
        if re.search(rx, rest):
            return False
    return True
