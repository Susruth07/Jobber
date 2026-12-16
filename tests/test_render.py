import pytest

from jobber import render

BANK = {
    "meta": {"summary": "Engineer."},
    "skills": [{"name": "Python", "group": "Languages", "level": "core"},
               {"name": "Go", "group": "Languages", "level": "familiar"}],
    "roles": [{"id": "acme", "company": "Acme", "title": "Engineer - Platform", "start": "2024-10", "end": "present",
               "location": "Austin, TX",
               "achievements": [{"id": "acme-x", "variants": {"tech": "Built a <fast> thing.", "impact": "Cut cost 10%."}}]}],
    "education": [{"school": "State U", "degree": "B.S. CS", "year": 2019}],
    "presets": {"backend": {"acme": ["acme-x.tech"]}},
}
PROFILE = {"name": "Pat Doe", "email": "pat@example.com", "linkedin": "https://linkedin.com/in/pat"}


def test_resume_html_is_plain_ordered_and_escaped():
    sel = render.preset_selection(BANK, "backend")
    assert sel["skills"] == {"Languages": ["Python"]}            # only core skills
    page = render.build_html(BANK, PROFILE, sel)
    assert [page.index(h) for h in render.HEADINGS] == sorted(page.index(h) for h in render.HEADINGS)
    assert "Engineer - Platform" in page and "Oct 2024 – Present" in page   # title untouched, en dash
    assert "Built a &lt;fast&gt; thing." in page
    assert "<table" not in page and "<img" not in page


def test_unknown_preset_or_bullet_is_rejected():
    with pytest.raises(KeyError):
        render.preset_selection(BANK, "nope")
    with pytest.raises(KeyError):
        render.bullet_text(BANK, "acme-x.lead")
