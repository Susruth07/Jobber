import copy

import pytest

from jobber.validate import validate

VERBS = {"led": "led", "owned": "led", "built": "built", "designed": "built", "helped": "contributed"}
TERMS = ["Python", "Go", "Kafka", "Terraform", "Rust", "Spring", "on-call"]

BANK = {
    "meta": {"career_start": "2016-06", "years_experience": 8, "can_claim_senior": False},
    "skills": [
        {"name": "Python", "level": "core", "used_at": ["acme"]},
        {"name": "Go", "level": "core", "used_at": ["acme"]},
        {"name": "Kafka", "level": "core", "used_at": [], "aliases": ["event streaming"]},
        {"name": "Terraform", "level": "familiar", "used_at": []},
    ],
    "roles": [
        {"id": "acme", "company": "Acme", "title": "Engineer", "start": "2022-03", "end": "present",
         "responsibilities": ["design reviews"], "role_metrics": [{"value": "6", "what": "team size"}],
         "achievements": [
             {"id": "acme-lat", "scope": "led_component", "scope_note": "authorization service", "skills": ["Go", "Kafka"],
              "metrics": [{"value": "40%", "what": "latency cut"}, {"value": "12M", "what": "requests a day"}],
              "variants": {"tech": "Redesigned the authorization service in Go, cutting latency 40%."}},
             {"id": "acme-api", "scope": "built", "skills": ["Python"], "metrics": [],
              "variants": {"tech": "Developed internal APIs in Python."}}]},
        {"id": "beta", "company": "Beta", "title": "Developer", "start": "2019-01", "end": "2022-02",
         "responsibilities": [], "role_metrics": [],
         "achievements": [{"id": "beta-q", "scope": "built", "skills": ["Python"], "metrics": [],
                           "variants": {"tech": "Wrote queue workers in Python."}}]},
    ],
}

GOOD = {
    "summary": "Engineer with 8 years of backend work in Python and Go.",
    "skills": {"Languages": ["Python", "Go"], "Familiar": ["Terraform"]},
    "roles": [
        {"role_id": "acme", "bullets": [
            {"ref": "acme-lat.tech", "rewrite": "Owned the authorization service redesign in Go, cutting latency nearly 40%."},
            {"ref": "acme-api.tech"},
            {"from_responsibility": "design reviews", "text": "Ran design reviews for a team of 6 engineers."}]},
        {"role_id": "beta", "bullets": ["beta-q.tech"]},
    ],
}


def edit(fn):
    sel = copy.deepcopy(GOOD)
    fn(sel)
    return sel


def bullet(sel, i=0, role=0):
    return sel["roles"][role]["bullets"][i]


BAD = {
    "invented number": lambda s: bullet(s).update(rewrite="Owned the authorization service in Go, cutting latency 70%."),
    "unconfirmed technology": lambda s: bullet(s).update(rewrite="Owned the authorization service redesign in Go and Rust."),
    "technology outside the role": lambda s: bullet(s, 1).update(rewrite="Developed internal APIs with Kafka.") or None,
    "led verb on built work": lambda s: bullet(s, 1).update(rewrite="Led internal APIs in Python."),
    "led_component without owned part": lambda s: bullet(s).update(rewrite="Led the payments platform redesign in Go."),
    "changed title": lambda s: s["roles"][0].update(title="Senior Engineer"),
    "changed date": lambda s: s["roles"][1].update(end="2023-01"),
    "omitted role": lambda s: s["roles"].pop(),
    "reordered roles": lambda s: s["roles"].reverse(),
    "unknown ref": lambda s: s["roles"][0]["bullets"].append("acme-nope.tech"),
    "unknown responsibility": lambda s: bullet(s, 2).update(from_responsibility="cooking"),
    "unknown role": lambda s: s["roles"].append({"role_id": "zeta", "bullets": []}),
    "senior when not allowed": lambda s: s.update(summary="Senior engineer with 8 years in Python."),
    "familiar skill under a normal label": lambda s: s["skills"].update(Cloud=["Terraform"]),
    "skill not in the bank": lambda s: s["skills"].update(Cloud=["Pulumi"]),
    "banned phrase": lambda s: bullet(s).update(rewrite="Owned the authorization service in Go, a seamless redesign."),
    "repeated verb": lambda s: bullet(s, 1).update(rewrite="Owned internal APIs in Python."),
    "bullet too long": lambda s: bullet(s).update(rewrite="Owned the authorization service in Go " + "and more " * 30),
}


def test_good_selection_passes_unchanged():
    assert validate(BANK, GOOD, TERMS, VERBS) == []


def test_words_your_own_bank_uses_and_longer_skill_names_are_not_flagged():
    bank = copy.deepcopy(BANK)
    bank["skills"].append({"name": "Spring Boot", "level": "core", "used_at": ["acme"]})
    bank["roles"][0]["responsibilities"].append("on-call rotation")
    sel = edit(lambda s: bullet(s, 1).update(rewrite="Developed on-call tooling in Python and Spring Boot."))
    assert validate(bank, sel, TERMS, VERBS) == []


@pytest.mark.parametrize("name", BAD)
def test_bad_selection_is_rejected(name):
    assert validate(BANK, edit(BAD[name]), TERMS, VERBS), name
