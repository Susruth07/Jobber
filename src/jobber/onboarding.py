"""`jobber init` asks the questions; `jobber doctor` says what is missing. Neither prints your answers."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from jobber import discover, search, watchlist
from jobber.config import DEFAULTS, load_yaml, read_yaml, save_yaml, user_dir


def _ask(ask, question: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    return ask(f"{question}{hint}: ").strip() or default


def _ask_yes(ask, question: str, default: bool) -> bool:
    return search.yes(ask(f"{question} (y/n) [{'y' if default else 'n'}]: "), default)


def _ask_required_yes(ask, question: str) -> str:
    """Legal questions have no default: keep asking until the answer is yes or no."""
    while True:
        a = ask(f"{question} (y/n): ").strip().lower()
        if a[:1] in ("y", "n"):
            return "Yes" if a[0] == "y" else "No"


def _ask_list(ask, question: str, default: list[str]) -> list[str]:
    raw = _ask(ask, f"{question} (comma separated)", ", ".join(default))
    return [x.strip() for x in raw.split(",") if x.strip()]


def init(ask=input) -> int:
    folder = user_dir()
    folder.mkdir(parents=True, exist_ok=True)
    print(f"Setting up {folder}. Press Enter to accept the value in [brackets].")

    if (folder / "profile.yaml").exists():
        print("profile.yaml already exists, keeping it.")
    else:
        profile = read_yaml(DEFAULTS / "profile.template.yaml")
        for key, q in (("name", "Full name"), ("email", "Email"), ("phone", "Phone"), ("location", "City, state"),
                       ("linkedin", "LinkedIn URL"), ("github", "GitHub URL")):
            profile[key] = _ask(ask, q)
        a = profile["answers"]
        a["authorized_to_work_us"] = _ask_required_yes(ask, "Are you authorized to work in the US?")
        a["require_sponsorship"] = _ask_required_yes(ask, "Will you now or later need visa sponsorship?")
        a["us_citizen"] = _ask_required_yes(ask, "Are you a US citizen?")
        a["willing_to_relocate"] = _ask_required_yes(ask, "Are you willing to relocate?")
        a["remote_preference"] = _ask(ask, "Remote, hybrid or onsite preference", "Remote or Hybrid")
        a["earliest_start"] = _ask(ask, "Earliest start", "2 weeks")
        a["salary_expectation"] = _ask(ask, "Salary expectation", a["salary_expectation"])
        save_yaml("profile.yaml", profile)

    if (folder / "search.yaml").exists():
        print("search.yaml already exists, keeping it.")
    else:
        s = read_yaml(DEFAULTS / "roles" / "software" / "search.yaml")
        s["titles"]["include"] = _ask_list(ask, "Job titles to search for", s["titles"]["include"])
        s["titles"]["exclude"] = _ask_list(ask, "Drop titles containing", s["titles"]["exclude"])
        loc = s["locations"]
        loc["anywhere"] = _ask_yes(ask, "Search anywhere in the US?", True)
        if not loc["anywhere"]:
            loc["places"] = _ask_list(ask, "Cities or two-letter state codes", [])
        loc["remote"] = _ask_yes(ask, "Include remote jobs?", True)
        s["drop_clearance_jobs"] = _ask_yes(ask, "Drop jobs that need a security clearance?", True)
        save_yaml("search.yaml", s)

    if not (folder / "resume.yaml").exists():
        shutil.copy(DEFAULTS / "resume.template.yaml", folder / "resume.yaml")
    if not (folder / "watchlist.yaml").exists():
        names = _ask_list(ask, "Companies you most want to work for, if any", [])
        save_yaml("watchlist.yaml", {"companies": [{"name": n} for n in names]})
        if names:
            discover.discover([(n, []) for n in names], extended=True)   # so they get collected

    print("Done. Run `jobber doctor` to check, then `jobber daily`.")
    return 0


def doctor() -> int:
    problems, notes = [], []
    folder = user_dir()
    print(f"user folder: {folder}")

    profile = read_yaml(folder / "profile.yaml")
    if not profile:
        problems.append("profile.yaml is missing: run `jobber init`")
    else:
        answers = profile.get("answers") or {}
        empty = [k for k in ("name", "email") if not profile.get(k)]
        empty += [k for k in ("require_sponsorship", "us_citizen") if answers.get(k) in (None, "")]      # an unquoted No is False
        if empty:
            notes.append("profile.yaml has no value for: " + ", ".join(empty))
    if not (folder / "search.yaml").exists():
        problems.append("search.yaml is missing: run `jobber init`")
    else:
        r = search.rules()
        if not r["titles_include"]:
            problems.append("search.yaml lists no job titles")
        if not r["anywhere"] and not r["places"] and not r["remote"]:
            problems.append("search.yaml allows no location at all")

    boards = load_yaml("companies.yaml", {}) or {}
    n = sum(len(v or []) for v in boards.values())
    print(f"job boards: {n}   watchlist: {len(watchlist.load())}")
    if not n:
        problems.append("no job boards: run `jobber discover`")
    if not (load_yaml("resume.yaml", {}) or {}).get("roles"):
        notes.append("resume.yaml is empty (needed for scoring and tailoring, not built yet)")
    cli = os.environ.get("CLAUDE_CLI_PATH")
    if not (cli and Path(cli).exists()) and not shutil.which("claude"):
        notes.append("Claude command-line tool not found (needed later for scoring)")

    for x in problems:
        print(f"  PROBLEM  {x}")
    for x in notes:
        print(f"  note     {x}")
    print("ready" if not problems else "not ready")
    return 1 if problems else 0
