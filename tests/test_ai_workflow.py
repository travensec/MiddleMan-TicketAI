"""AI workflow, validation rules, and OpenAI call handling (fake model; no API cost)."""
from types import SimpleNamespace

import httpx
import openai
import pytest
from conftest import detail, new_ticket, say, specialist, triage

from app import config
from app.ai import client as ai_client
from app.ai.client import AIError
from app.ai.schemas import StepUpdate, TriageResult


def test_early_warning_raised_once_while_ai_keeps_helping(client):
    tid = new_ticket(client, "I cannot connect to the corporate VPN and can't work").json()["ticket"]["id"]
    d = detail(client, tid)
    assert d["priority"] == "P2" and d["early_warning"] and d["status"] == "AI Troubleshooting"
    say(client, tid, "ping works")
    assert [e["event_type"] for e in detail(client, tid)["events"]].count("early_warning") == 1


def test_backend_raises_too_low_ai_priority(client, live_ai):
    live_ai += [triage(priority="P4", blocks_essential_work=True), specialist()]
    d = detail(client, new_ticket(client, "VPN down, cannot work").json()["ticket"]["id"])
    assert d["priority"] == "P2" and d["early_warning"]


def test_p1_escalates_after_safe_first_steps(client, live_ai):
    live_ai += [triage(category="security", priority="P1", security_incident=True),
                specialist(reply="Disconnect from the network now.")]
    t = new_ticket(client, "Ransom note on my desktop").json()["ticket"]
    assert t["status"] == "Escalated"
    assert t["messages"][-2]["sender_type"] == "ai"


def test_ai_cannot_lower_priority(client, live_ai):
    live_ai += [triage(priority="P2"), specialist(suggested_priority="P4")]
    assert detail(client, new_ticket(client, "VPN down").json()["ticket"]["id"])["priority"] == "P2"


def test_steps_recorded_and_unknown_step_ids_ignored(client, live_ai):
    live_ai += [triage(), specialist()]
    tid = new_ticket(client, "No websites load").json()["ticket"]["id"]
    step_id = detail(client, tid)["steps"][0]["id"]
    live_ai.append(specialist(new_steps=[], step_updates=[
        StepUpdate(step_id=step_id, requester_result="IP is 169.254.x.x", outcome="not_resolved"),
        StepUpdate(step_id=9999, requester_result="fake", outcome="resolved")]))
    say(client, tid, "IP is 169.254.1.2")
    steps = detail(client, tid)["steps"]
    assert len(steps) == 1 and steps[0]["outcome"] == "not_resolved"


def test_ai_confirmed_fix_triggers_auto_close(client, live_ai):
    live_ai += [triage(), specialist()]
    tid = new_ticket(client, "No websites load").json()["ticket"]["id"]
    live_ai.append(specialist(requester_confirmed_fixed=True))
    t = say(client, tid, "flushing dns sorted it out").json()["ticket"]
    assert t["status"] == "Resolved" and t["auto_close_at"]
    assert t["messages"][-1]["sender_name"] == "Networking Specialist"


def test_suggestions_are_cleaned(client, live_ai):
    live_ai += [triage(), specialist(suggested_replies=["Talk to a technician", "a" * 100, "Fixed", "fixed", "X"])]
    t = new_ticket(client, "No websites load").json()["ticket"]
    assert t["suggested_replies"] == ["a" * 60, "Fixed", "X"]


def test_reroute_to_another_specialist(client, live_ai):
    live_ai += [triage(), specialist(reroute_to="software"), specialist(reply="Let's update the driver.")]
    t = new_ticket(client, "Wi-Fi keeps dropping after an update").json()["ticket"]
    assert t["messages"][-1]["sender_name"] == "Software Specialist"
    d = detail(client, t["id"])
    assert d["category"] == "software" and "rerouted" in [e["event_type"] for e in d["events"]]


def test_reroute_loop_is_capped(client, live_ai):
    live_ai += [triage(), specialist(reroute_to="software"), specialist(reroute_to="networking")]
    new_ticket(client, "Something odd")
    assert live_ai == []  # exactly 3 model calls


def test_unclear_issue_gets_clarifying_question(client, live_ai):
    live_ai += [triage(category="general", clarifying_question="Which app or device is affected?")]
    t = new_ticket(client, "it's broken").json()["ticket"]
    assert t["messages"][-1]["content"] == "Which app or device is affected?"
    assert t["assigned_agent"] is None and t["suggested_replies"]


def test_ai_failure_keeps_conversation_and_human_path(client, live_ai):
    live_ai.append(AIError("The AI service took too long to respond."))
    r = new_ticket(client, "Outlook crashes")
    assert r.status_code == 503
    t = r.json()["ticket"]
    assert t["messages"][0]["content"] == "Outlook crashes" and t["messages"][-1]["sender_type"] == "system"
    assert client.post(f"/api/my-tickets/{t['id']}/escalate", json={},
                       headers={"X-Visitor-Id": "test-visitor-0001"}).status_code == 200


def test_technician_takeover_during_ai_reply_wins(client, monkeypatch):
    monkeypatch.setattr(config, "AI_MODE", "live")

    def slow_model(instructions, context, schema, *, allow_search):
        if issubclass(schema, TriageResult):  # a technician acts while the AI is still "thinking"
            tid = client.get("/api/tickets").json()[0]["id"]
            client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1})
            client.patch(f"/api/tickets/{tid}", json={"priority": "P1"})
            return triage(priority="P4"), [], {"input": 1, "output": 1}
        return specialist(), [], {"input": 1, "output": 1}

    monkeypatch.setattr(ai_client, "call_model", slow_model)
    d = detail(client, new_ticket(client, "Monitor is black").json()["ticket"]["id"])
    assert d["status"] == "In Progress" and d["priority"] == "P1"
    assert not any(m["sender_type"] == "ai" for m in d["messages"])


def test_call_model_maps_timeout_to_friendly_error(monkeypatch):
    def boom(**_):
        raise openai.APITimeoutError(request=httpx.Request("POST", "https://api.openai.com/v1/responses"))
    monkeypatch.setattr(ai_client, "_get_client", lambda: SimpleNamespace(responses=SimpleNamespace(parse=boom)))
    with pytest.raises(AIError, match="too long"):
        ai_client.call_model("x", "y", TriageResult, allow_search=False)


def test_call_model_uses_only_real_citations(monkeypatch):
    seen = {}
    good = SimpleNamespace(type="url_citation", url="https://learn.microsoft.com/x", title="MS Learn")
    bad = SimpleNamespace(type="url_citation", url="javascript:alert(1)", title="bad")
    commentary = SimpleNamespace(type="message", phase="commentary",
                                 content=[SimpleNamespace(annotations=[SimpleNamespace(
                                     type="url_citation", url="https://example.com/draft", title="draft")])])
    response = SimpleNamespace(
        output_parsed=triage(),
        output=[commentary, SimpleNamespace(type="message", content=[SimpleNamespace(annotations=[good, bad])])],
        usage=SimpleNamespace(input_tokens=100, output_tokens=20))

    def parse(**kwargs):
        seen.update(kwargs)
        return response

    monkeypatch.setattr(ai_client, "_get_client", lambda: SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    result, sources, tokens = ai_client.call_model("x", "y", TriageResult, allow_search=True)
    assert result.category == "networking" and tokens == {"input": 100, "output": 20}
    assert sources == [{"title": "MS Learn", "url": "https://learn.microsoft.com/x"}]
    assert seen["tools"] == [{"type": "web_search"}] and seen["max_tool_calls"] == config.MAX_WEB_SEARCHES


def test_em_dashes_are_removed_from_ai_output(monkeypatch):
    response = SimpleNamespace(output_parsed=specialist(reply="Restart it — then retry—quickly.",
                                                        suggested_replies=["Done — works"]),
                               output=[], usage=None)
    monkeypatch.setattr(ai_client, "_get_client",
                        lambda: SimpleNamespace(responses=SimpleNamespace(parse=lambda **_: response)))
    from app.ai.schemas import SpecialistResult
    result, _, _ = ai_client.call_model("x", "y", SpecialistResult, allow_search=False)
    assert "—" not in result.reply + "".join(result.suggested_replies)
    assert result.reply == "Restart it, then retry, quickly."


# ------------------------------------------------------------------ speed setting

def test_reasoning_setting_is_dropped_if_the_model_rejects_it(monkeypatch):
    from app.ai import client as ai_client

    sent = []

    class FakeResponses:
        def parse(self, **request):
            sent.append("reasoning" in request)
            if "reasoning" in request:
                response = httpx.Response(400, request=httpx.Request("POST", "https://api.test"))
                raise openai.BadRequestError("Unsupported parameter: 'reasoning.effort'", response=response, body=None)
            return "ok"

    class FakeClient:
        responses = FakeResponses()

    monkeypatch.setattr(config, "REASONING_EFFORT", "low")
    monkeypatch.setattr(ai_client, "_reasoning_supported", True)
    monkeypatch.setattr(ai_client, "_get_client", lambda: FakeClient())
    assert ai_client._parse({}) == "ok" and ai_client._parse({}) == "ok"
    assert sent == [True, False, False]  # tried once, then never sent again
