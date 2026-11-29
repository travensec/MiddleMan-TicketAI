"""Cost and abuse protection."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from conftest import new_ticket, say

from app import config
from app.ai.client import AIError
from app.api.deps import client_ip


def test_visitor_limit_disabled_by_default(client):
    tid = new_ticket(client, "Outlook crashes").json()["ticket"]["id"]
    for _ in range(25):
        assert say(client, tid, "still broken").status_code == 200


def test_visitor_limit_when_enabled(client, monkeypatch):
    monkeypatch.setattr(config, "DEMO_MESSAGE_LIMIT", 2)
    tid = new_ticket(client, "Outlook crashes").json()["ticket"]["id"]
    assert say(client, tid, "still broken").status_code == 200
    assert say(client, tid, "again").status_code == 429
    assert say(client, tid, "I want a human technician").status_code == 200  # never blocked


def test_parallel_requests_cannot_exceed_limit(client, monkeypatch):
    monkeypatch.setattr(config, "DEMO_MESSAGE_LIMIT", 3)
    with ThreadPoolExecutor(max_workers=10) as pool:
        codes = list(pool.map(lambda i: new_ticket(client, f"Outlook crash {i}").status_code, range(12)))
    assert codes.count(201) == 3 and codes.count(429) == 9


def test_failed_ai_calls_still_count(client, live_ai, monkeypatch):
    monkeypatch.setattr(config, "DEMO_MESSAGE_LIMIT", 1)
    live_ai.append(AIError("The AI service returned an unusable response."))
    assert new_ticket(client, "Outlook crashes").status_code == 503
    assert new_ticket(client, "Excel crashes").status_code == 429


def test_daily_budget_falls_back_to_simulated_replies(client, live_ai, monkeypatch):
    monkeypatch.setattr(config, "GLOBAL_DAILY_AI_LIMIT", 0)
    assert new_ticket(client, "Outlook crashes").json()["ticket"]["messages"][-1]["simulated"] is True
    assert live_ai == []  # the paid model was never called


def test_forwarded_ip_uses_rightmost_entry(monkeypatch):
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", True)
    request = SimpleNamespace(headers={"x-forwarded-for": "6.6.6.6, 203.0.113.9"}, client=None)
    assert client_ip(request) == "203.0.113.9"


def test_technician_actions_are_rate_limited(client, monkeypatch):
    monkeypatch.setattr(config, "TECH_ACTIONS_PER_HOUR", 2)
    tid = new_ticket(client, "Monitor is black").json()["ticket"]["id"]
    codes = [client.post(f"/api/tickets/{tid}/notes", json={"technician_id": 1, "note": "n"}).status_code
             for _ in range(3)]
    assert codes == [200, 200, 429]


def test_busy_ai_returns_503_and_refunds_the_reply(client, monkeypatch):
    from app import repository as repo
    from app.services import limits
    monkeypatch.setattr(config, "MAX_CONCURRENT_AI_TURNS", 1)
    monkeypatch.setattr(config, "DEMO_MESSAGE_LIMIT", 5)
    with limits.ai_slot():  # another chat is holding the only slot
        r = new_ticket(client, "Outlook crashes")
    assert r.status_code == 503 and r.json()["ticket"]["messages"][0]["content"] == "Outlook crashes"
    assert repo.ai_replies_since(24, limits.hash_ip("testclient")) == 0


def test_requester_writes_are_rate_limited(client, monkeypatch):
    monkeypatch.setattr(config, "REQUESTER_ACTIONS_PER_HOUR", 2)
    codes = [new_ticket(client, f"Printer issue {i}").status_code for i in range(3)]
    assert codes == [201, 201, 429]
