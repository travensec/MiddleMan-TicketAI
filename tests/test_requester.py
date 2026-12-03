"""Requester (employee chat) flows."""
from conftest import OTHER_VISITOR, VISITOR, detail, new_ticket, say
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.seed import seed_demo_data


def test_create_ticket_in_mock_mode(client):
    r = new_ticket(client, "My computer is on Wi-Fi but no websites load")
    assert r.status_code == 201
    t = r.json()["ticket"]
    assert t["code"] == "IT-1001" and t["status"] == "AI Troubleshooting"
    assert t["messages"][-1]["sender_type"] == "ai" and t["messages"][-1]["simulated"] is True
    assert len(t["suggested_replies"]) == 3
    assert len(detail(client, t["id"])["steps"]) == 2


def test_conversation_survives_restart(client):
    tid = new_ticket(client, "Outlook crashes when I open it").json()["ticket"]["id"]
    with TestClient(app) as fresh:
        assert len(fresh.get(f"/api/my-tickets/{tid}", headers=VISITOR).json()["messages"]) == 2


def test_input_validation(client):
    assert new_ticket(client, "   ").status_code == 422
    assert new_ticket(client, "x" * (config.MAX_MESSAGE_CHARS + 1)).status_code == 422
    assert client.post("/api/my-tickets", json={"message": "hi"}, headers={"X-Visitor-Id": ""}).status_code == 400
    assert new_ticket(client, "hello", employee_id=999).status_code == 422


def test_duplicate_submission_returns_same_ticket(client):
    first = new_ticket(client, "Printer is jammed").json()["ticket"]["id"]
    assert new_ticket(client, "Printer is jammed").json()["ticket"]["id"] == first
    assert len(client.get("/api/tickets").json()) == 1


def test_visitors_only_see_their_own_tickets(client):
    tid = new_ticket(client, "Printer is jammed").json()["ticket"]["id"]
    assert client.get(f"/api/my-tickets/{tid}", headers=OTHER_VISITOR).status_code == 404
    assert say(client, tid, "hi", headers=OTHER_VISITOR).status_code == 404
    assert client.get("/api/my-tickets", headers=OTHER_VISITOR).json() == []
    assert "visitor_id" not in detail(client, tid)


def test_seed_tickets_cannot_be_impersonated(client):
    seed_demo_data()
    assert client.get("/api/my-tickets/1", headers={"X-Visitor-Id": "seed:demo"}).status_code == 400


def test_immediate_human_request_skips_ai(client):
    t = new_ticket(client, "I'd like to speak to an IT technician").json()["ticket"]
    assert t["status"] == "Escalated"
    assert [m["sender_type"] for m in t["messages"]] == ["requester", "ai"]  # only the handoff note
    assert "technician has been notified" in t["messages"][-1]["content"]
    assert detail(client, t["id"])["diagnostic_summary"] is None  # unknown, not invented


def test_human_request_mid_conversation_keeps_same_ticket(client):
    tid = new_ticket(client, "Outlook crashes when I open it").json()["ticket"]["id"]
    r = say(client, tid, "can I talk to a real person?")
    assert r.json()["ticket"]["status"] == "Escalated" and r.json()["ticket"]["id"] == tid


def test_escalation_is_never_duplicated(client):
    tid = new_ticket(client, "Outlook crashes when I open it").json()["ticket"]["id"]
    for _ in range(3):
        assert client.post(f"/api/my-tickets/{tid}/escalate", json={}, headers=VISITOR).status_code == 200
    assert [e["event_type"] for e in detail(client, tid)["events"]].count("escalated") == 1


def test_saying_its_fixed_starts_auto_close(client, monkeypatch):
    tid = new_ticket(client, "Outlook crashes when I open it").json()["ticket"]["id"]
    t = say(client, tid, "Reopening it fixed it, it works now").json()["ticket"]
    assert t["status"] == "Resolved" and t["auto_close_at"]
    assert "close in" in t["messages"][-1]["content"]
    monkeypatch.setattr(config, "AUTO_CLOSE_SECONDS", 0)


def test_auto_close_after_countdown(client, monkeypatch):
    monkeypatch.setattr(config, "AUTO_CLOSE_SECONDS", -1)  # already due
    tid = new_ticket(client, "Excel is slow").json()["ticket"]["id"]
    client.post(f"/api/my-tickets/{tid}/resolve", headers=VISITOR)
    t = client.get(f"/api/my-tickets/{tid}", headers=VISITOR).json()
    assert t["status"] == "Closed"
    assert [e["event_type"] for e in detail(client, tid)["events"]].count("closed") == 1


def test_writing_during_countdown_cancels_auto_close(client):
    tid = new_ticket(client, "Excel is slow").json()["ticket"]["id"]
    client.post(f"/api/my-tickets/{tid}/resolve", headers=VISITOR)
    t = say(client, tid, "Actually, Word is slow too").json()["ticket"]
    assert t["status"] == "AI Troubleshooting" and t["auto_close_at"] is None


def test_typing_presence_is_visible_to_technicians(client):
    tid = new_ticket(client, "Outlook crashes when I open it").json()["ticket"]["id"]
    assert client.post(f"/api/my-tickets/{tid}/typing", headers=VISITOR).status_code == 204
    assert detail(client, tid)["activity"]["requester_typing"] == "Jordan Reyes"
    assert any(row["live"] for row in client.get("/api/tickets").json())


def test_double_submit_while_processing_is_rejected(client):
    from app.services.common import processing_lock
    tid = new_ticket(client, "Excel is slow").json()["ticket"]["id"]
    with processing_lock(tid):
        assert say(client, tid, "hello?").status_code == 409


def test_ai_responding_flag_visible_during_turn(client, monkeypatch):
    from app.ai import workflow
    seen = {}
    original = workflow.run

    def spy(state):
        tid = client.get("/api/tickets").json()[0]["id"]
        seen["technician"] = client.get(f"/api/tickets/{tid}").json()["activity"]["ai_responding"]
        return original(state)

    monkeypatch.setattr(workflow, "run", spy)
    new_ticket(client, "Excel is slow")
    assert seen["technician"] is True


def test_upgrades_a_v1_database_without_losing_data(tmp_path, monkeypatch):
    import sqlite3

    from app import db
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "v1.db"))
    db.init_db()
    # Turn the fresh database back into the v1 layout, with one existing conversation.
    legacy = sqlite3.connect(config.DATABASE_PATH)
    legacy.executescript("""
        DROP TABLE messages;
        CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id INTEGER NOT NULL REFERENCES tickets(id),
            sender_type TEXT NOT NULL CHECK (sender_type IN ('employee','ai','technician','system')),
            sender_name TEXT NOT NULL, content TEXT NOT NULL, sources TEXT NOT NULL DEFAULT '[]',
            simulated INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        ALTER TABLE troubleshooting_steps RENAME COLUMN requester_result TO employee_result;
        INSERT INTO tickets (visitor_id, employee_id, summary, original_description, created_at, updated_at)
            VALUES ('v', 1, 's', 'd', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00');
        INSERT INTO messages (ticket_id, sender_type, sender_name, content, created_at)
            VALUES (1, 'employee', 'Jordan', 'old message', '2026-01-01T00:00:00+00:00');
    """)
    legacy.close()
    db.init_db()
    with db.connect() as conn:
        row = conn.execute("SELECT sender_type, content FROM messages").fetchone()
        assert tuple(row) == ("requester", "old message")
        assert "requester_result" in {r["name"] for r in conn.execute("PRAGMA table_info(troubleshooting_steps)")}


def test_failed_upgrade_rolls_back_completely(tmp_path, monkeypatch):
    import sqlite3

    import pytest

    from app import db
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "v1.db"))
    db.init_db()
    legacy = sqlite3.connect(config.DATABASE_PATH)
    legacy.executescript("""
        DROP TABLE messages;
        CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id INTEGER NOT NULL,
            sender_type TEXT NOT NULL CHECK (sender_type IN ('employee','ai','technician','system')),
            sender_name TEXT NOT NULL, content TEXT NOT NULL, sources TEXT NOT NULL DEFAULT '[]',
            simulated INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        INSERT INTO messages (ticket_id, sender_type, sender_name, content, created_at)
            VALUES (99, 'employee', 'Jordan', 'orphan', '2026-01-01T00:00:00+00:00');
    """)
    legacy.close()
    with pytest.raises(sqlite3.IntegrityError):  # ticket 99 doesn't exist: the copy fails
        db.init_db()
    check = sqlite3.connect(config.DATABASE_PATH)
    tables = {r[0] for r in check.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "messages_v1" not in tables
    assert check.execute("SELECT content FROM messages").fetchone() == ("orphan",)  # old data intact


def test_buttons_post_the_requesters_words_first(client):
    tid = new_ticket(client, "Outlook crashes when I open it").json()["ticket"]["id"]
    t = client.post(f"/api/my-tickets/{tid}/escalate", json={}, headers=VISITOR).json()["ticket"]
    assert [(m["sender_type"], m["content"][:21]) for m in t["messages"][-2:]] == [
        ("requester", "I'd like to talk to a"), ("ai", "I've passed ticket **")]
    tid = new_ticket(client, "Excel is slow").json()["ticket"]["id"]
    t = client.post(f"/api/my-tickets/{tid}/resolve", headers=VISITOR).json()["ticket"]
    assert t["messages"][-2]["content"] == "My issue is resolved." and t["status"] == "Resolved"


def test_details_are_filled_in_while_a_technician_owns_the_ticket(client):
    tid = new_ticket(client, "My laptop won't connect to anything").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1})
    say(client, tid, "I'm on Windows 11, a Dell Latitude 5440, and it shows error 0x80070005")
    d = detail(client, tid)
    assert d["operating_system"] == "Windows 11" and d["device_info"].startswith("Dell Latitude")
    assert d["error_messages"] == ["0x80070005"]


def test_technician_edits_lock_out_ai_updates(client):
    tid = new_ticket(client, "My laptop won't connect").json()["ticket"]["id"]
    client.post(f"/api/tickets/{tid}/claim", json={"technician_id": 1})
    r = client.put(f"/api/tickets/{tid}/details", json={"technician_id": 1, "operating_system": "macOS 15",
                                                        "error_messages": ["  E42  ", ""]})
    assert r.json()["details_locked"] is True and r.json()["error_messages"] == ["E42"]
    say(client, tid, "Actually I'm on Windows 11 with error 0x80070005")
    d = detail(client, tid)
    assert d["operating_system"] == "macOS 15" and d["error_messages"] == ["E42"]
