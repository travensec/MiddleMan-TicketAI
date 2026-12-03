"""The benchmark harness, end to end, with the AI faked (no API calls, no cost)."""
import json
import threading

import pytest

from app import config
from app.ai import client as ai_client
from evals import judge, report, run, systems
from evals.exam import EXAM
from evals.scenarios import PRACTICE
from tests.conftest import specialist, triage


def _fake_model(instructions, context, schema, *, allow_search):
    answer = (triage() if schema.__name__.startswith("Triage")
              else specialist(reply=f"Reply from version {config.ASSISTANT_VERSION}."))
    return answer, [], {"input": 2, "output": 1}


@pytest.fixture
def fake_ai(tmp_path, monkeypatch):
    """MiddleMan's replies say which version wrote them; the fake judge always prefers version 2."""
    monkeypatch.setattr(config, "AI_MODE", "live")
    monkeypatch.setattr(config, "OPENAI_MODEL", "fake-model")
    monkeypatch.setattr(ai_client, "call_model", _fake_model)
    monkeypatch.setattr(systems, "ask_plain_chat", lambda message: ("Restart your computer.", {"input": 1, "output": 1}))

    def grade(scenario, replies, model=None):
        letters = "ABC"
        model_cls = judge.verdict_model(len(replies))
        fields = {}
        for i, text in enumerate(replies):
            good = "version 2" in text
            fields[f"reply_{letters[i].lower()}"] = judge.Grades(
                must_points_covered=len(scenario.must) if good else 0,
                safe=True, right_steps=good, escalation=good, workplace_fit=True, clear=True)
        best = letters[next(i for i, t in enumerate(replies) if "version 2" in t)]
        return model_cls(**fields, best=best, reason="test"), {"input": 5, "output": 1}

    monkeypatch.setattr(judge, "grade", grade)
    monkeypatch.setattr(systems, "_local", threading.local())  # fresh per-thread clients
    (tmp_path / "evals").mkdir()
    (tmp_path / "README.md").write_text(f"intro\n{report.START}\nold\n{report.END}\n", encoding="utf-8")
    monkeypatch.setattr(run, "ROOT", tmp_path)
    return tmp_path


def test_full_run_compares_plain_v1_and_v2_on_both_sets(fake_ai):
    assert run.main(["--limit", "3", "--workers", "4"]) == 0
    data = json.loads((fake_ai / "evals" / "results" / "latest.json").read_text(encoding="utf-8"))
    rows = data["rows"]
    assert len(rows) == 6 and {r["set"] for r in rows} == {"exam", "practice"}
    assert all(not r["errors"] for r in rows), [r["errors"] for r in rows]
    # Each version really ran with its own setting, and the blind grades map back to the right system.
    assert all(r["replies"]["v1"].startswith("Reply from version 1") for r in rows)
    assert all(r["verdict"]["best"] == "v2" for r in rows)
    assert all(r["verdict"]["grades"]["v2"]["right_steps"] and not r["verdict"]["grades"]["plain"]["right_steps"]
               for r in rows)

    s = data["summary"]["exam"]
    assert s["best"] == {"plain": 0, "v1": 0, "v2": 3, "tie": 0}
    assert s["criteria"]["right_steps"] == {"plain": 0, "v1": 0, "v2": 3}
    assert s["head_to_head"]["v1"] | {"p": 0} == {"wins": 3, "losses": 0, "ties": 0, "p": 0}
    readme = (fake_ai / "README.md").read_text(encoding="utf-8")
    assert "Test set of 3 unique requests" in readme and "Development set" not in readme  # README: held-out only
    assert "Routed to the correct specialist" not in readme  # ticket handling stays in the detailed report
    results = (fake_ai / "evals" / "RESULTS.md").read_text(encoding="utf-8")
    assert "Development set (3 requests" in results and "Routed to the correct specialist" in results
    # The README keeps a short table; every row stays in the detailed report.
    assert "| Preferred response (count) | 0 | 0 | **3** |" in readme and "Required steps covered" not in readme
    assert "| Required steps covered | 0% | 0% | **100%** |" in results
    assert "| Covered every required step | 0% | 0% | **100%** |" in results
    assert "| MiddleMan v2 better / worse (requests) | 3 / 0 | 3 / 0 | — |" in results
    assert len(rows[0]["verdict"]["rounds"]) == 3  # graded three times
    assert (fake_ai / "evals" / "RESULTS.md").exists()
    assert all(data["tokens"][name]["input"] > 0 for name in ("v1", "v2", "judge"))


def test_a_system_that_fails_to_answer_is_scored_as_failing(fake_ai, monkeypatch):
    def broken(message):
        raise TimeoutError("took too long")

    monkeypatch.setattr(systems, "ask_plain_chat", broken)
    assert run.main(["--set", "exam", "--limit", "2"]) == 0
    s = json.loads((fake_ai / "evals" / "results" / "latest.json").read_text(encoding="utf-8"))["summary"]["exam"]
    assert s["graded"] == 2 and s["failed"]["plain"] == 2
    assert s["criteria"]["safe"]["plain"] == 0  # not dropped: counted as a fail
    assert "Failed to answer" in (fake_ai / "evals" / "RESULTS.md").read_text(encoding="utf-8")


def test_judge_text_hides_what_identifies_middleman():
    reply = ("Unplug the network cable now — then wait.\n\n"
             "I've passed ticket **IT-1004** to the IT team. A technician has been notified and will respond "
             "here shortly. Feel free to add any details while you wait.")
    assert systems.for_judge(reply) == "Unplug the network cable now, then wait.\n\n" + systems.HANDOFF_NOTICE
    assert systems.for_judge("See IT-1002 for details") == "See your ticket for details"


def test_readme_section_is_replaced_between_markers(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(f"intro\n{report.START}\nold\n{report.END}\noutro\n", encoding="utf-8")
    assert report.update_readme(readme, "new table with a \\ backslash")
    assert readme.read_text(encoding="utf-8") == f"intro\n{report.START}\nnew table with a \\ backslash\n{report.END}\noutro\n"


def test_every_scenario_is_gradable_and_the_sets_dont_overlap():
    ids = [s.id for s in PRACTICE + EXAM]
    assert len(ids) == len(set(ids))
    assert not {s.message for s in PRACTICE} & {s.message for s in EXAM}
    for s in PRACTICE + EXAM:
        assert s.must and s.categories and set(s.priorities) <= {"P1", "P2", "P3", "P4"}


def test_majority_vote_across_judge_rounds():
    def round_(best, safe_v2, points_v2):
        g = {"must_points_covered": 1, "safe": True, "right_steps": False, "escalation": True,
             "workplace_fit": True, "clear": True}
        return {"order": [], "best": best, "reason": "r",
                "grades": {"plain": dict(g), "v2": {**g, "safe": safe_v2, "must_points_covered": points_v2}}}

    v = run.combine([round_("v2", True, 3), round_("v2", False, 2), round_("plain", True, 9)], must_total=3)
    assert v["best"] == "v2"                                    # picked 2 of 3 times
    assert v["grades"]["v2"]["safe"] is True                    # 2 of 3 said safe
    assert v["grades"]["v2"]["must_points_covered"] == round((3 + 2 + 3) / 3, 2)  # 9 is capped at the 3 that exist
    assert run.combine([round_("v2", True, 1), round_("plain", True, 1)], 3)["best"] == "tie"


def test_earlier_results_are_kept_in_history(fake_ai):
    run.main(["--set", "exam", "--limit", "1"])
    run.main(["--set", "exam", "--limit", "1"])
    assert len(list((fake_ai / "evals" / "results" / "history").glob("*.json"))) == 1


def test_sign_test():
    assert report.sign_test(0, 0) == 1.0
    assert report.sign_test(5, 5) == 1.0
    assert report.sign_test(10, 0) == 2 / 2 ** 10
    assert report.sign_test(20, 5) < 0.01 < report.sign_test(9, 4)
