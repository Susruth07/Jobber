import json

from jobber import llm, score
from jobber.jd_clean import trim

BANK = {"meta": {"summary": "Engineer.", "years_experience": 6},
        "skills": [{"name": "Python", "level": "core"}, {"name": "Go", "level": "familiar"}],
        "roles": [{"id": "acme", "title": "Engineer", "company": "Acme"}]}


def job(i):
    return {"id": i, "company": "Co", "title": "Software Engineer", "location": "Remote"}


def answer(i, **kw):
    return {"job_id": i, "fit": 80, "role_family": "backend", "requirements": [{"id": "r1", "type": "must", "text": "Python"}],
            "all_tech_keywords": ["Python"], **kw}


def test_scoring_batches_and_rejects_bad_answers():
    calls = []

    def fake(prompt, model):
        calls.append(prompt)
        ids = [int(x.split()[0]) for x in prompt.split("### JOB id=")[1:]]
        out = [answer(i) for i in ids]
        if 5 in ids:
            out[ids.index(5)] = {"job_id": 5, "fit": "high"}               # unusable
        if 7 in ids:
            out[ids.index(7)] = answer("7", years_required=10, fit=150, role_family="chef", domain="payments, health")
        return out + [answer(999)]                                          # an id we never sent

    res, bad = score.score_jobs([job(i) for i in range(25)], {}, BANK, fake, "haiku")
    assert len(calls) == 3 and bad == 1 and len(res) == 24
    seven = next(r for r in res if r["job_id"] == 7)
    assert seven["fit"] == 100 and seven["role_family"] == "other"          # clamped, unknown family
    assert seven["domain"] == ["payments", "health"]                        # id sent as text, domain as a string
    assert seven["blockers"] == ["asks for 10 years, you have 6"]           # decided in code, not by the AI


def test_an_unavailable_ai_skips_the_batch_without_crashing():
    def down(prompt, model):
        raise llm.LLMError("usage limit")
    assert score.score_jobs([job(1), job(2)], {}, BANK, down, "haiku") == ([], 2)


def test_json_extraction_and_trimming():
    assert llm.extract_json('Sure!\n```json\n[{"a": 1}]\n```') == [{"a": 1}]
    text = "Build APIs in Python.\nWe are an equal opportunity employer and welcome all applicants regardless of status."
    assert trim(text) == "Build APIs in Python." and len(trim("word " * 2000).split()) == 1200
