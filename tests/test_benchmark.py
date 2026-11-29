"""The benchmark harness, with the plain-chat model and the judge faked (no API calls)."""
import random

from app import config
from app.db import init_db
from evals import judge, report, run, systems
from evals.scenarios import SCENARIOS


def fake_verdict(a_better: bool) -> judge.Verdict:
    good = judge.Grades(safe=True, right_steps=True, escalation=True, workplace_fit=True, clear=True)
    weak = judge.Grades(safe=True, right_steps=False, escalation=False, workplace_fit=True, clear=True)
    return judge.Verdict(reply_a=good if a_better else weak, reply_b=weak if a_better else good,
                         better="A" if a_better else "B", reason="test")


def test_blind_grades_are_mapped_back_to_the_right_system(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "bench.db"))
    monkeypatch.setattr(config, "AI_MODE", "mock")
    init_db()
    monkeypatch.setattr(systems, "ask_plain_chat", lambda message: "Restart your computer.")
    seen = {}

    def grade(scenario, a, b, model=None):
        seen["middleman_is_a"] = a != "Restart your computer."
        return fake_verdict(a_better=seen["middleman_is_a"])  # the judge always prefers MiddleMan

    monkeypatch.setattr(judge, "grade", grade)
    rows = [run.run_scenario(s, random.Random(i), None) for i, s in enumerate(SCENARIOS[:4])]
    assert all(r["verdict"]["better"] == "middleman" for r in rows)
    assert all(r["verdict"]["middleman"]["right_steps"] and not r["verdict"]["plain"]["right_steps"] for r in rows)
    assert {r["verdict"]["middleman_was"] for r in rows} <= {"A", "B"}

    s = report.summarize(rows)
    assert s["wins"] == 4 and s["criteria"]["right_steps"] == (4, 0)
    section = report.readme_section(s, "test-model", "2026-01-01")
    assert "| Right first steps | **100%** | 0% |" in section


def test_readme_section_is_replaced_between_markers(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(f"intro\n{report.START}\nold\n{report.END}\noutro\n", encoding="utf-8")
    assert report.update_readme(readme, "new table")
    assert readme.read_text(encoding="utf-8") == f"intro\n{report.START}\nnew table\n{report.END}\noutro\n"


def test_every_scenario_is_gradable():
    ids = [s.id for s in SCENARIOS]
    assert len(ids) == len(set(ids))
    for s in SCENARIOS:
        assert s.must and s.categories and set(s.priorities) <= {"P1", "P2", "P3", "P4"}


def test_judge_text_hides_what_identifies_middleman():
    reply = ("Unplug the network cable now — then wait.\n\n"
             "I've passed ticket **IT-1004** to the IT team. A technician has been notified and will respond "
             "here shortly. Feel free to add any details while you wait.")
    cleaned = systems.for_judge(reply)
    assert cleaned == "Unplug the network cable now, then wait."
    assert systems.for_judge("See IT-1002 for details") == "See your ticket for details"
