"""Technician portal flows."""
from conftest import VISITOR, detail, new_ticket, say


def test_full_technician_lifecycle(client):
    tid = new_ticket(client, "My monitor is black").json()["ticket"]["id"]
    assert client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 2}).json()["status"] == "In Progress"
    assert client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1}).status_code == 409

    client.post(f"/api/tickets/{tid}/messages", json={"technician_id": 2, "message": "On my way."})
    chat = client.get(f"/api/my-tickets/{tid}", headers=VISITOR).json()
    assert chat["messages"][-1]["sender_type"] == "technician"

    # Once a human owns the ticket, the AI stays quiet.
    assert say(client, tid, "thanks").json()["ticket"]["messages"][-1]["sender_type"] == "requester"

    client.post(f"/api/tickets/{tid}/notes", json={"technician_id": 2, "note": "Swapped cable"})
    assert [(n["author"], n["text"]) for n in detail(client, tid)["notes"]] == [("Sam Okafor", "Swapped cable")]

    assert client.patch(f"/api/tickets/{tid}", json={"status": "Closed"}).status_code == 409
    assert client.patch(f"/api/tickets/{tid}", json={"status": "Resolved"}).status_code == 422
    r = client.patch(f"/api/tickets/{tid}", json={"status": "Resolved", "resolution_summary": "Replaced cable"})
    assert r.json()["status"] == "Resolved" and r.json()["auto_close_at"] is None
    assert client.patch(f"/api/tickets/{tid}", json={"status": "Closed"}).json()["status"] == "Closed"
    assert client.patch(f"/api/tickets/{tid}", json={"priority": "P1"}).status_code == 409


def test_unassign_returns_ticket_to_queue(client):
    tid = new_ticket(client, "My monitor is black").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1})
    t = client.patch(f"/api/tickets/{tid}", json={"technician_id": None}).json()
    assert t["technician_id"] is None and t["status"] == "Escalated"
    assert "technician_unassigned" in [e["event_type"] for e in t["events"]]
    # An omitted technician_id leaves the assignment alone.
    client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 3})
    assert client.patch(f"/api/tickets/{tid}", json={"priority": "P2"}).json()["technician_id"] == 3


def test_reassign_to_another_technician(client):
    tid = new_ticket(client, "My monitor is black").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1})
    t = client.patch(f"/api/tickets/{tid}", json={"technician_id": 2}).json()
    assert t["technician_name"] == "Sam Okafor" and t["status"] == "In Progress"


def test_technicians_cannot_hand_back_to_ai(client):
    tid = new_ticket(client, "Monitor is black").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1})
    assert client.patch(f"/api/tickets/{tid}", json={"status": "AI Troubleshooting"}).status_code == 409
    assert "AI Troubleshooting" not in detail(client, tid)["allowed_statuses"]


def test_priority_override_validation_and_warning_ack(client):
    tid = new_ticket(client, "VPN is down and I can't work").json()["ticket"]["id"]
    assert client.patch(f"/api/tickets/{tid}", json={"priority": "P4"}).json()["priority"] == "P4"
    assert client.patch(f"/api/tickets/{tid}", json={"priority": "P9"}).status_code == 422
    r = client.post(f"/api/tickets/{tid}/acknowledge-warning", json={"technician_id": 1})
    assert r.json()["early_warning_acknowledged"] is True


def test_technician_typing_is_visible_to_requester(client):
    tid = new_ticket(client, "Monitor is black").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/typing", json={"technician_id": 1})
    assert client.get(f"/api/my-tickets/{tid}", headers=VISITOR).json()["activity"]["technician_typing"] == "Alex Carter"


def test_dashboard_and_feed(client):
    tid = new_ticket(client, "VPN is down and I can't work").json()["ticket"]["id"]
    stats = client.get("/api/dashboard").json()
    assert stats["open"] == 1 and stats["early_warnings"] == 1
    feed = client.get("/api/feed").json()
    assert feed[0]["code"] == f"IT-{1000 + tid}"
    assert {item["kind"] for item in feed} == {"early_warning"}  # no routine AI bookkeeping


def test_closing_applies_other_edits_atomically(client):
    tid = new_ticket(client, "My monitor is black").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1})
    client.patch(f"/api/tickets/{tid}", json={"status": "Resolved", "resolution_summary": "Cable"})
    t = client.patch(f"/api/tickets/{tid}", json={"status": "Closed", "priority": "P2"}).json()
    assert t["status"] == "Closed" and t["priority"] == "P2"
    assert [e["event_type"] for e in t["events"]].count("closed") == 1


def test_requester_reply_during_countdown_returns_to_technician(client):
    tid = new_ticket(client, "My monitor is black").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1})
    client.post(f"/api/my-tickets/{tid}/resolve", headers=VISITOR)
    t = say(client, tid, "Oh wait, it went black again").json()["ticket"]
    assert t["status"] == "In Progress" and t["messages"][-1]["sender_type"] == "requester"


def test_auto_close_also_happens_on_technician_reads(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "AUTO_CLOSE_SECONDS", -1)
    tid = new_ticket(client, "Excel is slow").json()["ticket"]["id"]
    client.post(f"/api/my-tickets/{tid}/resolve", headers=VISITOR)
    assert detail(client, tid)["status"] == "Closed"


def test_feed_excludes_internal_notes_and_ai_replies(client):
    tid = new_ticket(client, "Excel is slow").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/notes", json={"technician_id": 1, "note": "secret note"})
    kinds = {item["kind"] for item in client.get("/api/feed").json()}
    assert "note" not in kinds and "message_ai" not in kinds


def test_transitions_are_compare_and_set(client):
    from app import repository as repo
    tid = new_ticket(client, "Monitor is black").json()["ticket"]["id"]
    assert repo.transition(tid, ["Resolved"], {"status": "Closed"}) is False  # it's not Resolved
    assert detail(client, tid)["status"] == "AI Troubleshooting"


def test_escalating_an_assigned_ticket_returns_it_to_the_queue(client):
    tid = new_ticket(client, "Monitor is black").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1})
    t = client.patch(f"/api/tickets/{tid}", json={"status": "Escalated"}).json()
    assert t["status"] == "Escalated" and t["technician_id"] is None
    assert client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 2}).status_code == 200


def test_technician_marks_step_outcomes(client):
    tid = new_ticket(client, "My computer is on Wi-Fi but no websites load").json()["ticket"]["id"]
    step = detail(client, tid)["steps"][0]["id"]
    r = client.patch(f"/api/tickets/{tid}/steps/{step}", json={"technician_id": 1, "outcome": "not_resolved"})
    assert r.json()["steps"][0]["outcome"] == "not_resolved"
    assert all(e["event_type"] != "step_updated" for e in r.json()["events"])  # working state, not history
    assert client.patch(f"/api/tickets/{tid}/steps/999", json={"technician_id": 1, "outcome": "resolved"}).status_code == 404
