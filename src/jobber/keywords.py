"""Keyword queue (TAILORING.md section 6): technologies jobs ask for that are not in your bank.

`tailor` adds them to state/keyword_queue.yaml. You type an answer next to each one
(used@<role>[,<role>] | core | familiar | no), then `jobber keywords apply` writes the yes answers into
resume.yaml and remakes the affected PDFs without the AI. Nothing unanswered is ever put on a resume.
Not built yet: the weekly gap report.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import yaml

from jobber import render
from jobber.config import load_yaml, output_dir, state_dir, user_dir


def queue_path() -> Path:
    return state_dir() / "keyword_queue.yaml"


def load_queue() -> list[dict]:
    p = queue_path()
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or []) if p.exists() else []


def save_queue(queue: list[dict]) -> None:
    head = ("# For each keyword set answer: used@<role>[,<role>] | core | familiar | no\n"
            "# then run: uv run jobber keywords apply\n")
    queue_path().write_text(head + yaml.safe_dump(queue, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8")


def _no_list() -> set[str]:
    p = state_dir() / "keyword_no.txt"
    return set(p.read_text(encoding="utf-8").lower().splitlines()) if p.exists() else set()


def known_names(bank: dict) -> set[str]:
    return {n.lower() for s in bank.get("skills", []) for n in [s["name"], *s.get("aliases", [])]}


def _day_data(day: Path) -> tuple[list[dict], dict[int, dict]]:
    """Scored jobs of the day, and the saved selections by job id."""
    src = day / "scored.json"
    jobs = json.loads(src.read_text(encoding="utf-8"))["jobs"] if src.exists() else []
    sels = {}
    for f in (day / "selections").glob("*.json"):
        sel = json.loads(f.read_text(encoding="utf-8"))
        sels[sel["job_id"]] = sel
    return jobs, sels


def merge(queue: list[dict], jobs: list[dict], sels: dict[int, dict], skip: set[str]) -> list[dict]:
    """Add the day's unknown keywords. Running it twice for the same jobs counts them once. Typed answers are kept."""
    hidden = lambda k: k in skip or k.removesuffix("s") in skip          # "MCP servers" when you have "MCP server"
    by_key = {q["keyword"].lower(): q for q in queue}
    today: dict[str, set[int]] = {}
    for job in jobs:
        proposed = {p["keyword"]: p.get("skills_line") for p in sels.get(job["id"], {}).get("proposed", []) if p.get("keyword")}
        for kw in [*job["score"].get("all_tech_keywords", []), *proposed]:
            key = kw.strip().lower()
            if not key or hidden(key):
                continue
            q = by_key.setdefault(key, {"keyword": kw.strip(), "answer": "", "group": "", "jobs": [], "examples": []})
            q["group"] = q["group"] or proposed.get(kw) or ""
            if job["id"] not in q["jobs"]:
                q["jobs"].append(job["id"])
                if len(q["examples"]) < 3:
                    q["examples"].append(f"{job['company']}: {job['title']}")
            today.setdefault(key, set()).add(job["id"])
    for key, q in by_key.items():
        q["seen_today"], q["seen_total"] = len(today.get(key, ())), len(q["jobs"])
    return sorted((q for k, q in by_key.items() if not hidden(k)), key=lambda q: (-q["seen_today"], -q["seen_total"]))


def update(day: Path) -> int:
    bank = load_yaml("resume.yaml", {}) or {}
    jobs, sels = _day_data(day)
    queue = merge(load_queue(), jobs, sels, known_names(bank) | _no_list())
    save_queue(queue)
    return len(queue)


def parse_answer(answer: str, role_ids: list[str]) -> tuple[str, list[str]] | None:
    """(level, used_at) for a yes answer, ("no", []) for no, None if it cannot be understood."""
    a = str(answer).strip().lower()
    if a in ("no", "false"):
        return "no", []
    if a in ("core", "familiar"):
        return a, []
    if a.startswith("used@"):
        roles = [r.strip() for r in a[5:].split(",") if r.strip()]
        if roles and all(r in role_ids for r in roles):
            return "core", roles
    return None


def add_skills(text: str, skills: list[dict]) -> str:
    """Insert skill lines at the end of the skills list, leaving the rest of the file (and its comments) untouched."""
    lines = text.splitlines(keepends=True)
    start = next(i for i, ln in enumerate(lines) if ln.startswith("skills:"))
    end = start + 1
    while end < len(lines) and (lines[end].startswith(("  - ", "    ", "#")) or not lines[end].strip()):
        end += 1
    while not lines[end - 1].startswith(("  ", "skills:")):
        end -= 1
    new = ["  - {name: %s, group: %s, level: %s, used_at: [%s]}\n"
           % (json.dumps(s["name"]), json.dumps(s["group"]), s["level"], ", ".join(s["used_at"])) for s in skills]
    if lines[start].rstrip() == "skills: []":
        lines[start] = "skills:\n"
    return "".join(lines[:end] + new + lines[end:])


def apply(date_: str | None = None) -> None:
    path = user_dir() / "resume.yaml"
    bank = load_yaml("resume.yaml", {}) or {}
    roles = [r["id"] for r in bank.get("roles", [])]
    groups = {s.get("group") for s in bank.get("skills", [])}
    queue, rest, add, no = load_queue(), [], [], []
    for q in queue:
        got = parse_answer(q.get("answer", ""), roles) if q.get("answer") not in ("", None) else None
        if got is None:
            if q.get("answer") not in ("", None):
                print(f"  {q['keyword']}: answer '{q['answer']}' not understood (roles: {', '.join(roles)})")
            rest.append(q)
        elif got[0] == "no":
            no.append(q["keyword"])
        else:
            add.append({"name": q["keyword"], "level": got[0], "used_at": got[1],
                        "group": q["group"] if q.get("group") in groups else "Other"})
    if add:
        text = add_skills(path.read_text(encoding="utf-8"), add)
        yaml.safe_load(text)                                  # never save a file that no longer loads
        tmp = path.with_suffix(".yaml.tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
    if no:
        with (state_dir() / "keyword_no.txt").open("a", encoding="utf-8") as f:
            f.write("".join(k + "\n" for k in no))
    save_queue(rest)
    print(f"keywords: {len(add)} added to resume.yaml, {len(no)} set to never ask again, {len(rest)} still open")
    if add:
        remake(output_dir() / (date_ or date.today().isoformat()), add)


def remake(day: Path, added: list[dict]) -> None:
    """Put the newly confirmed skills on today's resumes for jobs that asked for them. No AI."""
    bank, profile = load_yaml("resume.yaml", {}) or {}, load_yaml("profile.yaml", {}) or {}
    jobs, sels = _day_data(day)
    for job in jobs:
        sel = sels.get(job["id"])
        asked = {k.lower() for k in job["score"].get("all_tech_keywords", [])}
        asked |= {p.get("keyword", "").lower() for p in (sel or {}).get("proposed", [])}
        new = [s for s in added if s["name"].lower() in asked]
        pdf = next((day / "resumes" / str(job["id"])).glob("*.pdf"), None)
        if not sel or not new or not pdf:
            continue
        for s in new:
            group = "Familiar" if s["level"] == "familiar" else s["group"]
            sel["skills"].setdefault(group, []).append(s["name"])
        sel["proposed"] = [p for p in sel.get("proposed", []) if p.get("keyword", "").lower() not in {s["name"].lower() for s in new}]
        try:
            render.make_pdf(bank, profile, sel, pdf, page_limit=1)
        except ValueError as e:
            print(f"  {job['company']}: PDF left as it was ({e})")
            continue
        (day / "selections" / f"{job['id']}.json").write_text(json.dumps(sel, indent=2), encoding="utf-8")
        print(f"  {job['company']}: PDF remade with {', '.join(s['name'] for s in new)}")


def show() -> None:
    queue = load_queue()
    if not queue:
        print("keywords: nothing to answer")
    for q in queue[:25]:
        print(f"  {q['keyword']:<28} today {q.get('seen_today', 0):>2}  total {q.get('seen_total', 0):>3}  {q.get('answer') or ''}")
    if queue:
        print(f"{len(queue)} open. Answer them in {queue_path()}, then run `uv run jobber keywords apply`.")
