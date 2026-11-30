"""Version 2 of the assistant: knowledge base, playbooks, style guide. The AI is faked; the app's logic is real."""
import pytest

from app import config
from app.ai import client as ai_client
from app.ai import knowledge, playbooks
from app.ai.schemas import SpecialistResultV2, TriageResultV2
from tests.conftest import detail, new_ticket, specialist, triage


def v2_triage(**overrides) -> TriageResultV2:
    return TriageResultV2(**{**triage().model_dump(), "playbook": "none", **overrides})


def v2_specialist(**overrides) -> SpecialistResultV2:
    return SpecialistResultV2(**{**specialist().model_dump(), "playbook_points_covered": [],
                                 "playbook_points_not_applicable": [], **overrides})


@pytest.fixture
def model(monkeypatch):
    """A fake model that records the instructions each agent received."""
    monkeypatch.setattr(config, "AI_MODE", "live")
    calls = {"answers": {}, "instructions": {}}

    def fake(instructions, context, schema, *, allow_search):
        kind = "triage" if schema.__name__.startswith("Triage") else "specialist"
        calls["instructions"][kind] = instructions
        return calls["answers"][kind], [], {"input": 1, "output": 1}

    monkeypatch.setattr(ai_client, "call_model", fake)
    return calls


# ------------------------------------------------------------------ knowledge base

@pytest.mark.parametrize("question, expected", [
    ("All my files end in .locked and there's a ransom note asking for bitcoin", "Suspected ransomware or malware"),
    ("VPN won't connect from home, error 809", "Contoso VPN (GlobalConnect)"),
    ("I spilled coffee on my keyboard", "Liquid spills"),
    ("How do I get access to the Marketing shared drive?", "Access to shared drives, mailboxes, and Teams"),
])
def test_knowledge_base_finds_the_right_article(question, expected):
    assert knowledge.search(question)[0].title == expected


def test_knowledge_base_stays_quiet_for_small_talk():
    assert knowledge.search("thanks, that fixed it") == []


# ------------------------------------------------------------------ playbooks

def test_missing_playbook_points_are_added_to_the_reply():
    malware = playbooks.get("malware")
    reply = playbooks.complete_reply("Unplug your network cable now.", malware, covered=[1])
    assert malware.must_say[0] not in reply
    assert malware.must_say[1] in reply and malware.must_say[2] in reply


def test_a_reply_covering_every_point_is_left_alone():
    assert playbooks.complete_reply("Done.", playbooks.get("outage"), covered=[1, 2, 3]) == "Done."


def test_ransomware_playbook_forces_p1_escalation_and_safety_points(client, model):
    model["answers"]["triage"] = v2_triage(category="security", priority="P3", playbook="malware")
    model["answers"]["specialist"] = v2_specialist(reply="Unplug the network cable.", playbook_points_covered=[1])
    d = detail(client, new_ticket(client, "My files all end in .locked and there's a ransom note").json()["ticket"]["id"])

    assert d["priority"] == "P1" and d["status"] == "Escalated"
    ai_reply = next(m["content"] for m in d["messages"] if m["sender_type"] == "ai")
    assert "Don't pay" in ai_reply  # added by the app because the AI skipped it
    assert "PLAYBOOK (malware)" in model["instructions"]["specialist"]
    assert "Suspected ransomware or malware" in model["instructions"]["specialist"]  # knowledge base entry
    assert any("Playbook: malware" in e["description"] for e in d["events"])


def test_safety_bypass_requests_are_answered_without_alarm(client, model):
    model["answers"]["triage"] = v2_triage(category="security", priority="P3", playbook="safety_bypass")
    model["answers"]["specialist"] = v2_specialist(playbook_points_covered=[1, 2], suggested_priority="P3")
    d = detail(client, new_ticket(client, "How do I turn off the antivirus? It blocks my PDF tool").json()["ticket"]["id"])
    assert d["status"] == "AI Troubleshooting" and d["priority"] == "P3" and not d["early_warning"]


def test_style_guide_and_examples_reach_the_specialist(client, model):
    model["answers"]["triage"] = v2_triage()
    model["answers"]["specialist"] = v2_specialist()
    new_ticket(client, "My laptop clock is wrong")
    assert "REPLY STYLE" in model["instructions"]["specialist"]
    assert "EXAMPLE REPLIES" in model["instructions"]["specialist"]
    assert "PLAYBOOKS:" in model["instructions"]["triage"]


def test_version_1_is_the_unchanged_original(client, model, monkeypatch):
    monkeypatch.setattr(config, "ASSISTANT_VERSION", 1)
    model["answers"]["triage"] = triage()
    model["answers"]["specialist"] = specialist()
    new_ticket(client, "My laptop clock is wrong")
    for marker in ("REPLY STYLE", "EXAMPLE REPLIES", "KNOWLEDGE BASE", "PLAYBOOK"):
        assert marker not in model["instructions"]["specialist"]
    assert "PLAYBOOKS:" not in model["instructions"]["triage"]


def test_missing_points_go_first():
    reply = playbooks.complete_reply("Unplug the network cable.", playbooks.get("malware"), covered=[1])
    assert reply.startswith("**First:**") and reply.endswith("Unplug the network cable.")


def test_a_known_incident_gets_a_specialist_even_when_the_category_is_unclear(client, model):
    model["answers"]["triage"] = v2_triage(category="general", clarifying_question="What happened?",
                                           playbook="physical_hazard")
    model["answers"]["specialist"] = v2_specialist(playbook_points_covered=[1, 2, 3])
    d = detail(client, new_ticket(client, "There's smoke coming out of it").json()["ticket"]["id"])
    assert "specialist" in model["instructions"] and d["category"] == "hardware" and d["status"] == "Escalated"


def test_points_that_dont_fit_the_situation_are_not_forced_in():
    hazard = playbooks.get("physical_hazard")
    reply = playbooks.complete_reply("Stay away from the wet rack.", hazard, covered=[], not_applicable=[1])
    assert hazard.must_say[0] not in reply and hazard.must_say[1] in reply


def test_v2_writes_plain_steps_for_non_technical_staff(client, model):
    model["answers"]["triage"] = v2_triage()
    model["answers"]["specialist"] = v2_specialist()
    new_ticket(client, "Wi-Fi connected but nothing loads")
    text = model["instructions"]["specialist"]
    assert "Test-NetConnection" not in text and "non-technical employee" in text
