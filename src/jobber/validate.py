"""Validator: checks a resume selection against the bullet bank before it is rendered (TAILORING.md section 7).

validate(bank, selection) returns a list of error strings; an empty list means the selection may be rendered.
Plain bank bullets (a bare reference) are trusted: you approved them. Everything the AI wrote or reworded
(rewrites, responsibility bullets, summary, skills) is checked.
Not done yet: bullet-pattern warnings, the verb list is short (unknown verbs are not flagged).
"""
from __future__ import annotations

import re
from datetime import date

from jobber.config import shared_file

BANNED = re.compile(r"(?i)spearhead|leverag|utiliz|synergy|passionate|results-driven|dynamic|cutting-edge|seamless"
                    r"|responsible for|worked on|various|fast-paced")
FIRST_PERSON = re.compile(r"(?i)\b(I|me|my|we|our)\b")
RANK = {"contributed": 1, "built": 2, "led": 3}
SCOPE_CAP = {"led": 3, "led_component": 3, "built": 2, "contributed": 1}
MAX_CHARS, MAX_SUMMARY_WORDS = 210, 50


def load_verbs(role_pack: str = "software") -> dict[str, str]:
    p = shared_file(f"roles/{role_pack}/verbs.txt")
    out = {}
    for ln in p.read_text(encoding="utf-8").splitlines() if p.exists() else []:
        parts = ln.split("\t")
        if len(parts) == 2 and not ln.startswith("#"):
            out[parts[0].strip().lower()] = parts[1].strip()
    return out


def _magnitude(num: str, unit: str) -> float:
    return float(num.replace(",", "")) * {"K": 1e3, "M": 1e6, "B": 1e9}.get(unit.upper(), 1)


def numbers(text: str) -> list[float]:
    """Numbers in a text. Years (1900-2100) are ignored."""
    out = []
    for num, unit in re.findall(r"(?<![A-Za-z0-9.])\$?(\d[\d,]*\.?\d*)\s?([KMB]\b|%)?", text):
        v = _magnitude(num.rstrip(".,"), unit if unit != "%" else "")
        if not 1900 <= v <= 2100:
            out.append(v)
    return out


def _years(bank: dict) -> int:
    meta = bank.get("meta") or {}
    if meta.get("years_experience"):
        return int(meta["years_experience"])
    y, _, m = str(meta.get("career_start", "")).partition("-")
    return int((date.today() - date(int(y), int(m or 1), 1)).days / 365.25) if y.isdigit() else 0


def _first_word(text: str) -> str:
    return (re.findall(r"[A-Za-z]+", text) or [""])[0].lower()


def validate(bank: dict, sel: dict, terms: list[str] | None = None, verbs: dict | None = None) -> list[str]:
    from jobber.filter import _term_re, load_terms
    terms = list(terms) if terms is not None else list(load_terms())
    verbs = load_verbs() if verbs is None else verbs
    errs: list[str] = []
    meta = bank.get("meta") or {}
    skills = {}
    for s in bank.get("skills", []):
        for n in [s["name"], *s.get("aliases", [])]:
            skills[n.lower()] = s
    terms += [n for n in (s["name"] for s in skills.values())]
    term_res = {t: _term_re(t) for t in dict.fromkeys(terms)}
    roles = {r["id"]: r for r in bank["roles"]}
    ach = {a["id"]: (r["id"], a) for r in bank["roles"] for a in r["achievements"]}
    years = _years(bank)

    def numbers_ok(text: str, allowed_metrics: list[dict], where: str):
        bare = text
        for rx in term_res.values():                     # "Route 53", "OAuth 2.0" are names, not claims
            bare = rx.sub(" ", bare)
        pool = [years] + [v for m in allowed_metrics for v in numbers(m["value"])]
        for n in numbers(bare):
            if not any(abs(n - p) <= 0.1 * p for p in pool if p):
                errs.append(f"{where}: number {n:g} is not in the bank's metrics")

    def own_words(*rs: dict) -> str:
        """Everything you already approved for these roles: duties, facts and bullet wording."""
        return "\n".join(t for r in rs for t in [*r.get("responsibilities", []),
                         *(x for a in r["achievements"] for x in [a.get("facts", ""), *a.get("variants", {}).values()])])

    def tech_ok(text: str, allowed: set[str] | None, where: str, approved: str):
        """allowed = canonical skill names usable here; None = any skill in the bank (summary).
        A word your own bank already uses for this role is always fine."""
        for t, rx in sorted(term_res.items(), key=lambda x: -len(x[0])):     # "Spring Boot" before "Spring"
            if not rx.search(text):
                continue
            s = skills.get(t.lower())
            if not rx.search(approved):
                if s is None:
                    errs.append(f"{where}: technology '{t}' is not confirmed in the bank")
                elif allowed is not None and s["name"] not in allowed:
                    errs.append(f"{where}: '{t}' is not allowed here (not used in this role)")
            text = rx.sub(" ", text)

    def style_ok(text: str, where: str, own_words: bool, bullet: bool = True):
        if bullet and len(text) > MAX_CHARS:
            errs.append(f"{where}: {len(text)} characters (limit {MAX_CHARS})")
        if BANNED.search(text):
            errs.append(f"{where}: banned phrase '{BANNED.search(text).group(0)}'")
        if own_words and FIRST_PERSON.search(text):
            errs.append(f"{where}: first person")

    # roles: all present, newest first, nothing changed
    order = [r.get("role_id") for r in sel.get("roles", [])]
    if order != [r["id"] for r in bank["roles"]]:
        errs.append("roles must be all of the bank's roles, newest first, none omitted or reordered")
    for item in sel.get("roles", []):
        role = roles.get(item.get("role_id"))
        if role is None:
            errs.append(f"unknown role_id {item.get('role_id')}")
            continue
        for key in ("title", "company", "start", "end", "location"):
            if key in item and str(item[key]) != str(role.get(key)):
                errs.append(f"{role['id']}: {key} was changed")
        seen = []
        for b in item.get("bullets", []):
            b = {"ref": b} if isinstance(b, str) else b
            where = f"{role['id']} bullet"
            if "from_responsibility" in b:
                if b["from_responsibility"] not in role.get("responsibilities", []):
                    errs.append(f"{where}: responsibility '{b['from_responsibility']}' is not in the bank")
                    continue
                text = b.get("text", "")
                numbers_ok(text, role.get("role_metrics", []), where)
                tech_ok(text, {s["name"] for s in skills.values() if role["id"] in s.get("used_at", [])}, where, own_words(role))
                style_ok(text, where, True)
            else:
                ref = b.get("ref", "")
                aid, _, variant = ref.rpartition(".")
                if aid not in ach or ach[aid][0] != role["id"] or variant not in ach[aid][1].get("variants", {}):
                    errs.append(f"{where}: unknown bullet '{ref}' for this role")
                    continue
                a = ach[aid][1]
                text = b.get("rewrite") or a["variants"][variant]
                style_ok(text, where + " " + ref, bool(b.get("rewrite")))
                if b.get("rewrite"):
                    numbers_ok(text, a.get("metrics", []) + role.get("role_metrics", []), where + " " + ref)
                    allowed = set(a.get("skills", [])) | {s["name"] for s in skills.values() if role["id"] in s.get("used_at", [])}
                    tech_ok(text, allowed, where + " " + ref, own_words(role))
                    level = RANK.get(verbs.get(_first_word(text), ""), 0)
                    cap = SCOPE_CAP.get(a.get("scope"), 2)
                    if level > cap:
                        errs.append(f"{where} {ref}: verb '{_first_word(text)}' is stronger than scope '{a.get('scope')}'")
                    elif level == 3 and a.get("scope") == "led_component":
                        words = {w for w in re.findall(r"[a-z]{5,}", a.get("scope_note", "").lower())}
                        if not any(w in text.lower() for w in words):
                            errs.append(f"{where} {ref}: a led_component rewrite must name the part you owned")
            seen.append(_first_word(text))
        errs += [f"{role['id']}: verb '{v}' is used more than once" for v in dict.fromkeys(seen) if v and seen.count(v) > 1]

    # skills: confirmed, and 'familiar' only under the Familiar label
    for group, names in sel.get("skills", {}).items():
        for n in names:
            s = skills.get(n.lower())
            if s is None:
                errs.append(f"skills: '{n}' is not in the bank")
            elif s.get("level") == "unconfirmed":
                errs.append(f"skills: '{n}' is not confirmed")
            elif s.get("level") == "familiar" and group.lower() != "familiar":
                errs.append(f"skills: '{n}' is only familiar; put it under Familiar")

    # summary
    summary = sel.get("summary", "")
    if len(summary.split()) > MAX_SUMMARY_WORDS:
        errs.append(f"summary: {len(summary.split())} words (limit {MAX_SUMMARY_WORDS})")
    if re.search(r"(?i)\bsenior\b", summary) and not meta.get("can_claim_senior"):
        errs.append("summary: 'senior' is not allowed (can_claim_senior is false)")
    every = [m for r in bank["roles"] for m in r.get("role_metrics", [])] + \
            [m for _, a in ach.values() for m in a.get("metrics", [])]
    numbers_ok(summary, every, "summary")
    tech_ok(summary, None, "summary", own_words(*bank["roles"]))
    style_ok(summary, "summary", True, bullet=False)
    return errs
