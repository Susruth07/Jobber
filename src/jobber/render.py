"""[5] render: bullet bank + a selection -> a one-column, text-only resume PDF (TAILORING.md section 8).

A selection is {"summary": str, "skills": {group: [names]}, "roles": [{"role_id": id, "bullets": ["<achievement>.<variant>", ...]}]}.
Later steps (tailoring) produce selections; today a preset in the bank is turned into one.
"""
from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

from jobber.config import load_yaml, output_dir
from jobber.validate import validate

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
HEADINGS = ["SUMMARY", "SKILLS", "EXPERIENCE", "EDUCATION"]

CSS = """
@page { size: Letter; margin: 0.55in 0.6in; }
body { font-family: Calibri, Arial, Helvetica, sans-serif; font-size: 10.5pt; line-height: 1.28; color: #000; margin: 0; }
h1 { font-size: 19pt; text-align: center; margin: 0 0 2pt; }
.contact { text-align: center; margin-bottom: 6pt; }
a { color: #000; text-decoration: none; }
h2 { font-size: 11.5pt; font-weight: bold; margin: 9pt 0 3pt; padding-bottom: 1pt; border-bottom: 0.75pt solid #000; break-after: avoid; }
.role { display: flex; justify-content: space-between; margin-top: 5pt; font-weight: bold; break-after: avoid; }
.role .dates { font-weight: normal; white-space: nowrap; }
ul { margin: 2pt 0 0; padding-left: 15pt; }
li { margin-bottom: 1.5pt; break-inside: avoid; }
p { margin: 0 0 2pt; }
"""


def month(v) -> str:
    v = str(v)
    if v.lower() == "present":
        return "Present"
    y, _, m = v.partition("-")
    return f"{MONTHS[int(m) - 1]} {y}" if m else y


def preset_selection(bank: dict, name: str) -> dict:
    pre = (bank.get("presets") or {}).get(name)
    if not pre:
        raise KeyError(f"no preset '{name}' in resume.yaml (have: {', '.join(bank.get('presets') or {})})")
    groups: dict[str, list[str]] = {}
    for s in bank.get("skills", []):
        if s.get("level") == "core":
            groups.setdefault(s.get("group") or "Other", []).append(s["name"])
    return {"summary": (bank.get("meta") or {}).get("summary", ""), "skills": groups,
            "roles": [{"role_id": r["id"], "bullets": pre.get(r["id"], [])} for r in bank["roles"]]}


def bullet_text(bank: dict, item) -> str:
    """item: "<achievement>.<variant>", or a dict with ref (+ optional rewrite) or text (a responsibility bullet)."""
    if isinstance(item, dict):
        if item.get("rewrite") or item.get("text"):
            return item.get("rewrite") or item["text"]
        item = item["ref"]
    ref = item
    ach_id, _, variant = ref.rpartition(".")
    for r in bank["roles"]:
        for a in r["achievements"]:
            if a["id"] == ach_id:
                return a["variants"][variant]
    raise KeyError(f"unknown bullet {ref}")


def _link(url: str, text: str | None = None) -> str:
    shown = text or re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
    href = url if re.match(r"https?://|mailto:", url) else "https://" + url
    return f'<a href="{html.escape(href)}">{html.escape(shown)}</a>'


def build_html(bank: dict, profile: dict, sel: dict) -> str:
    e = html.escape
    contact = [e(profile[k]) for k in ("location", "phone") if profile.get(k)]
    if profile.get("email"):
        contact.append(_link("mailto:" + profile["email"], profile["email"]))
    for k in ("linkedin", "github"):
        if profile.get(k):
            contact.append(_link(profile[k]))
    roles = {r["id"]: r for r in bank["roles"]}
    out = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{e(profile.get('name', ''))} - Resume</title>"
           f"<style>{CSS}</style></head><body>", f"<h1>{e(profile.get('name', ''))}</h1>",
           f"<div class='contact'>{' | '.join(contact)}</div>"]
    if sel.get("summary"):
        out += ["<h2>SUMMARY</h2>", f"<p>{e(sel['summary'])}</p>"]
    out.append("<h2>SKILLS</h2>")
    out += [f"<p><b>{e(g)}:</b> {e(', '.join(names))}</p>" for g, names in sel["skills"].items() if names]
    out.append("<h2>EXPERIENCE</h2>")
    for item in sel["roles"]:
        r = roles[item["role_id"]]
        where = ", ".join(x for x in (r["company"], r.get("location")) if x)
        out.append(f"<div class='role'><span>{e(r['title'])}, {e(where)}</span>"
                   f"<span class='dates'>{month(r['start'])} – {month(r['end'])}</span></div>")
        out.append("<ul>" + "".join(f"<li>{e(bullet_text(bank, ref))}</li>" for ref in item["bullets"]) + "</ul>")
    out.append("<h2>EDUCATION</h2>")
    for ed in bank.get("education", []):
        out.append(f"<p><b>{e(ed['degree'])}</b>, {e(ed['school'])}, {e(str(ed['year']))}</p>")
    out.append("</body></html>")
    return "\n".join(out)


def render_pdf(page_html: str, path: Path) -> Path:
    from playwright.sync_api import sync_playwright
    path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(page_html)
        page.pdf(path=str(path), prefer_css_page_size=True, print_background=False)
        browser.close()
    return path


def check_pdf(path: Path, profile: dict, page_limit: int) -> list[str]:
    """Problems an ATS or a recruiter would notice. Empty list = fine."""
    from pypdf import PdfReader
    pages = [pg.extract_text() or "" for pg in PdfReader(path).pages]
    text = "\n".join(pages)
    problems = []
    if len(pages) > page_limit:
        problems.append(f"{len(pages)} pages, limit is {page_limit}")
    if len(pages) == 2 and len(pages[1]) < len(pages[0]) / 3:
        problems.append("page 2 is less than a third full")
    for what in ("name", "email"):
        if profile.get(what) and profile[what] not in text:
            problems.append(f"{what} not found in the extracted text")
    at = [text.find(h) for h in HEADINGS]
    if -1 in at or at != sorted(at):
        problems.append("section headings missing or out of order in the extracted text")
    return problems


TARGET = (7, 4, 3)          # bullets per role, newest first, on a one-page resume


def trim_one(sel: dict) -> bool:
    """Drop the last bullet of the role furthest over its target (older role on a tie). False if nothing is left to drop."""
    over = [(len(r["bullets"]) - TARGET[min(i, len(TARGET) - 1)], i) for i, r in enumerate(sel["roles"]) if len(r["bullets"]) > 2]
    if not over:
        return False
    sel["roles"][max(over)[1]]["bullets"].pop()
    return True


def make_pdf(bank: dict, profile: dict, sel: dict, out: Path, page_limit: int | None = None) -> list[str]:
    """Check the selection, write the PDF, return the layout problems found (empty = fine).
    With page_limit, bullets are dropped (from sel itself, without the AI) until the resume fits."""
    errors = validate(bank, sel)
    if errors:
        raise ValueError("the selection breaks the rules:\n  " + "\n  ".join(errors))
    from pypdf import PdfReader
    render_pdf(build_html(bank, profile, sel), out)
    while page_limit and len(PdfReader(out).pages) > page_limit and trim_one(sel):
        render_pdf(build_html(bank, profile, sel), out)
    return check_pdf(out, profile, page_limit or int((bank.get("meta") or {}).get("page_limit", 1)))


def run(preset: str, date_: str | None = None) -> Path:
    bank, profile = load_yaml("resume.yaml", {}) or {}, load_yaml("profile.yaml", {}) or {}
    if not bank.get("roles"):
        raise SystemExit("resume.yaml has no roles yet (Phase 2a).")
    sel = preset_selection(bank, preset)
    name = re.sub(r"[^A-Za-z0-9]+", "_", profile.get("name", "Resume")).strip("_")
    out = output_dir() / (date_ or date.today().isoformat()) / "resumes" / "base" / f"{name}_Resume_{preset}.pdf"
    try:
        problems = make_pdf(bank, profile, sel, out)
    except ValueError as e:
        raise SystemExit(f"resume not rendered, {e}")
    print(f"render: {out}")
    print("  checks: " + ("ok" if not problems else "; ".join(problems)))
    return out
