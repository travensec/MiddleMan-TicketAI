"""Shared fixtures. No test makes a real OpenAI call: the AI is mock mode or a fake model."""
from collections import defaultdict, deque

import pytest
from fastapi.testclient import TestClient

from app import config, presence
from app.ai import client as ai_client
from app.ai.schemas import SpecialistResult, TriageResult
from app.main import app
from app.services import limits

VISITOR = {"X-Visitor-Id": "test-visitor-0001"}
OTHER_VISITOR = {"X-Visitor-Id": "test-visitor-0002"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(config, "AI_MODE", "mock")
    monkeypatch.setattr(config, "DEMO_MESSAGE_LIMIT", 0)
    # In-memory state must not leak between tests.
    monkeypatch.setattr(limits, "_windows", defaultdict(deque))
    monkeypatch.setattr(presence, "_typing", {})
    monkeypatch.setattr(presence, "_ai_busy", set())
    monkeypatch.setattr(limits, "_ai_slots", None)
    with TestClient(app, headers=VISITOR) as c:  # technician calls act as the same browser by default
        yield c


@pytest.fixture
def live_ai(monkeypatch):
    """Live mode with a fake model. Tests append the results it should return, in order."""
    monkeypatch.setattr(config, "AI_MODE", "live")
    queue: list = []

    def fake_call_model(instructions, context, schema, *, allow_search):
        result = queue.pop(0)
        if isinstance(result, Exception):
            raise result
        return result, [], {"input": 10, "output": 5}

    monkeypatch.setattr(ai_client, "call_model", fake_call_model)
    return queue


# ------------------------------------------------------------------ helpers

def new_ticket(client, message, **extra):
    return client.post("/api/my-tickets", json={"message": message, **extra}, headers=VISITOR)


def say(client, ticket_id, message, headers=VISITOR):
    return client.post(f"/api/my-tickets/{ticket_id}/messages", json={"message": message}, headers=headers)


def detail(client, ticket_id):
    return client.get(f"/api/tickets/{ticket_id}").json()


def triage(**overrides) -> TriageResult:
    base = dict(category="networking", priority="P3", summary="Websites not loading", missing_information=[],
                clarifying_question="", security_incident=False, affects_multiple_users=False,
                blocks_essential_work=False, routing_explanation="test", requester_confirmed_fixed=False,
                suggested_replies=["It works now", "Still broken", "I see an error"])
    return TriageResult(**{**base, **overrides})


def specialist(**overrides) -> SpecialistResult:
    base = dict(reply="Run `ipconfig`.", reroute_to="none", requester_confirmed_fixed=False,
                diagnostic_summary="DNS suspected", potential_causes=["DNS"],
                new_steps=["Run ipconfig"], step_updates=[], symptoms=["No websites"], error_messages=[],
                device_info="", operating_system="Windows 11", recommended_next_steps=["Check DNS"],
                suggested_priority="P3", escalation_recommended=False, escalation_reason="",
                suggested_replies=["Here is the output", "It says 169.254", "Command not found"])
    return SpecialistResult(**{**base, **overrides})
