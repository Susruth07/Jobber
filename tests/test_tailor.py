import copy

from jobber import llm, render, tailor
from test_validate import BANK, GOOD

BANK = {**BANK, "presets": {"backend": {"acme": ["acme-api.tech"], "beta": ["beta-q.tech"]}}}
JOB = {"id": 7, "company": "Co", "title": "Engineer", "score": {"role_family": "other", "requirements": []}}
BAD = {**copy.deepcopy(GOOD), "summary": "Senior engineer with 8 years in Python."}      # senior is not allowed


def test_a_good_answer_is_used():
    sel = tailor.tailor_job(BANK, JOB, lambda p, m: GOOD, "sonnet")
    assert sel["job_id"] == 7 and "needs_review" not in sel


def test_a_bad_answer_is_retried_with_the_errors_then_fixed():
    prompts = []

    def ai(prompt, model):
        prompts.append(prompt)
        return BAD if len(prompts) == 1 else GOOD

    sel = tailor.tailor_job(BANK, JOB, ai, "sonnet")
    assert len(prompts) == 2 and "senior" in prompts[1] and "needs_review" not in sel


def test_two_bad_answers_or_a_dead_ai_fall_back_to_the_preset():
    for ai in (lambda p, m: BAD, lambda p, m: (_ for _ in ()).throw(llm.LLMError("limit"))):
        sel = tailor.tailor_job(BANK, JOB, ai, "sonnet")
        assert sel["needs_review"] and sel["errors"] and sel["preset"] == "backend"
        assert [r["bullets"] for r in sel["roles"]] == [["acme-api.tech"], ["beta-q.tech"]]


def test_the_bank_sent_to_the_ai_leaves_out_apple_only_wording():
    bank = copy.deepcopy(BANK)
    bank["roles"][0]["achievements"][1]["variants"]["apple"] = "Built the Secret internal tool."
    assert "Secret" not in tailor.bank_for_prompt(bank)


def test_overflow_trims_the_role_furthest_over_and_keeps_two_per_role():
    sel = {"roles": [{"bullets": list(range(13))}, {"bullets": list(range(6))}, {"bullets": list(range(4))}]}
    while render.trim_one(sel):
        pass
    assert [len(r["bullets"]) for r in sel["roles"]] == [2, 2, 2]
    sel = {"roles": [{"bullets": list(range(13))}, {"bullets": list(range(6))}, {"bullets": list(range(4))}]}
    for _ in range(9):
        render.trim_one(sel)
    assert [len(r["bullets"]) for r in sel["roles"]] == [7, 4, 3]


def test_cost_is_reported_at_the_daily_budget_and_after_twenty(monkeypatch):
    monkeypatch.setattr(llm, "day_cost", lambda: 6.0)
    assert [n for n in range(1, 23) if tailor.cost_line(n, 15)] == [15, 21, 22]


def test_current_team_work_comes_first_and_previous_is_capped():
    bank = {"roles": [{"achievements": [{"id": f"a-{n}", "team": t} for n, t in
                                        enumerate(["current", "previous", "previous", "previous"])]}]}
    pick = lambda *ns: {"roles": [{"bullets": [{"ref": f"a-{n}.tech"} for n in ns]}]}
    assert tailor.team_errors(bank, pick(0, 1, 2)) == []
    assert tailor.team_errors(bank, pick(1, 0))            # previous ahead of current
    assert tailor.team_errors(bank, pick(0, 1, 2, 3))      # three from the previous team
