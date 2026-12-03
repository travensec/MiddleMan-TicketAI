"""Each browser sees only its own tickets, in the chat and the Technician Portal."""
import pytest

from app import repository as repo
from app.db import connect
from app.services import lifecycle

ALICE = {"X-Visitor-Id": "alice-browser-0001"}
BOB = {"X-Visitor-Id": "bob-browser-00002"}


@pytest.fixture
def private(client):
    return client


def _new(client, headers, text):
    response = client.post("/api/my-tickets", json={"message": text}, headers=headers)
    assert response.status_code == 201
    return response.json()["ticket"]["id"]


def test_each_browser_sees_only_its_own_tickets(private):
    mine = _new(private, ALICE, "My printer is jammed")
    theirs = _new(private, BOB, "Outlook keeps crashing")
    assert [t["id"] for t in private.get("/api/tickets", headers=ALICE).json()] == [mine]
    assert [t["id"] for t in private.get("/api/tickets", headers=BOB).json()] == [theirs]
    assert private.get("/api/dashboard", headers=ALICE).json()["open"] == 1
    assert all(e["ticket_id"] == mine for e in private.get("/api/feed", headers=ALICE).json())


def test_another_browsers_ticket_looks_missing(private):
    theirs = _new(private, BOB, "Outlook keeps crashing")
    assert private.get(f"/api/tickets/{theirs}", headers=ALICE).status_code == 404
    claim = private.post(f"/api/tickets/{theirs}/claim", json={"technician_id": 1}, headers=ALICE)
    assert claim.status_code == 404
    assert private.get(f"/api/tickets/{theirs}", headers=BOB).status_code == 200


def test_a_new_browser_starts_blank(private):
    _new(private, ALICE, "My printer is jammed")
    fresh = {"X-Visitor-Id": "brand-new-browser"}
    assert private.get("/api/tickets", headers=fresh).json() == []
    assert private.get("/api/my-tickets", headers=fresh).json() == []


def test_old_tickets_are_deleted(private):
    old = _new(private, ALICE, "My printer is jammed")
    recent = _new(private, ALICE, "Outlook keeps crashing")
    with connect() as conn:
        conn.execute("UPDATE tickets SET updated_at = '2000-01-01T00:00:00+00:00' WHERE id = ?", (old,))
    lifecycle.remove_expired_tickets(force=True)
    assert repo.ticket_visitor(old) is None and repo.ticket_visitor(recent) == ALICE["X-Visitor-Id"]
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM messages WHERE ticket_id = ?", (old,)).fetchone()[0] == 0
