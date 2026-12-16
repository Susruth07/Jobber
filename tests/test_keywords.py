import yaml

from jobber import keywords


def job(i, kws):
    return {"id": i, "company": f"Co{i}", "title": "Engineer", "score": {"all_tech_keywords": kws}}


def test_queue_counts_once_keeps_answers_and_hides_known_and_no():
    jobs = [job(1, ["Go", "Python", "COBOL"]), job(2, ["go"])]
    q = keywords.merge([], jobs, {1: {"proposed": [{"keyword": "Go", "skills_line": "Languages"}]}}, {"python", "cobol"})
    assert [(x["keyword"], x["seen_today"], x["group"]) for x in q] == [("Go", 2, "Languages")]
    q[0]["answer"] = "core"
    again = keywords.merge(q, jobs, {}, set())
    go = next(x for x in again if x["keyword"] == "Go")
    assert go["answer"] == "core" and go["seen_total"] == 2


def test_answers_are_understood_or_refused():
    assert keywords.parse_answer("used@acme, beta", ["acme", "beta"]) == ("core", ["acme", "beta"])
    assert keywords.parse_answer("Familiar", []) == ("familiar", [])
    assert keywords.parse_answer(False, []) == ("no", [])                  # YAML reads a bare `no` as false
    assert keywords.parse_answer("used@nobody", ["acme"]) is None


def test_adding_skills_keeps_the_rest_of_the_file():
    text = "meta: {a: 1}\nskills:\n  - {name: Python, level: core}\n# note about roles\nroles: []\n"
    out = keywords.add_skills(text, [{"name": "C#", "group": "Other", "level": "core", "used_at": ["acme"]}])
    data = yaml.safe_load(out)
    assert [s["name"] for s in data["skills"]] == ["Python", "C#"] and data["roles"] == []
    assert "# note about roles" in out and out.index('"C#"') < out.index("# note")


def test_apply_adds_the_skill_and_puts_it_on_the_affected_resume(tmp_root, monkeypatch):
    import json
    from datetime import date
    (tmp_root / "resume.yaml").write_text(
        "skills:\n  - {name: Python, group: Languages, level: core}\nroles: [{id: acme, achievements: []}]\n", encoding="utf-8")
    day = tmp_root / "output" / date.today().isoformat()
    (day / "selections").mkdir(parents=True)
    (day / "resumes" / "1").mkdir(parents=True)
    (day / "resumes" / "1" / "r.pdf").write_bytes(b"")
    (day / "scored.json").write_text(json.dumps({"jobs": [job(1, ["Go"])]}), encoding="utf-8")
    (day / "selections" / "1.json").write_text(json.dumps({"job_id": 1, "skills": {}, "proposed": []}), encoding="utf-8")
    keywords.save_queue([{"keyword": "Go", "answer": "used@acme", "group": "Languages"},
                         {"keyword": "COBOL", "answer": False}, {"keyword": "Rust", "answer": ""}])
    made = []
    monkeypatch.setattr(keywords.render, "make_pdf", lambda *a, **k: made.append(a[2]))
    keywords.apply()
    assert made[0]["skills"] == {"Languages": ["Go"]}
    assert "used_at: [acme]" in (tmp_root / "resume.yaml").read_text(encoding="utf-8")
    assert [q["keyword"] for q in keywords.load_queue()] == ["Rust"] and "cobol" in keywords._no_list()
