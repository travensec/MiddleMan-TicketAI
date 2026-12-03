"""All database reads and writes.

Every query is parameterized ("?" placeholders), so user text is never executed
as SQL. Column names in dynamic UPDATEs come only from a fixed whitelist.

Write functions take an optional `conn`. Pass one (from `db.connect()`) to group
several writes into a single transaction; omit it for a standalone write.
"""
import json
import sqlite3
from contextlib import contextmanager

from app.db import connect, hours_ago, immediate_transaction, now

TICKET_JSON_FIELDS = ("symptoms", "error_messages", "potential_causes", "missing_information",
                      "recommended_next_steps", "sources")
MESSAGE_JSON_FIELDS = ("sources", "suggested_replies")

UPDATABLE_TICKET_FIELDS = frozenset({
    "technician_id", "category", "assigned_agent", "priority", "status", "summary",
    "diagnostic_summary", "routing_explanation", "device_info", "operating_system",
    "business_impact", "reroute_count", "early_warning", "early_warning_reason",
    "early_warning_at", "early_warning_acknowledged", "escalation_reason",
    "resolution_summary", "auto_close_at", "escalated_at", "resolved_at", "closed_at", "details_locked",
    *TICKET_JSON_FIELDS,
})

_TICKET_SELECT = """
SELECT t.*, e.name AS requester_name, e.department AS requester_department,
       e.email AS requester_email, tech.name AS technician_name
FROM tickets t
JOIN employees e ON e.id = t.employee_id
LEFT JOIN technicians tech ON tech.id = t.technician_id
"""


@contextmanager
def use_connection(conn):
    """Reuse the caller's transaction, or open a new one."""
    if conn is not None:
        yield conn
    else:
        with connect() as own:
            yield own


def ticket_code(ticket_id: int) -> str:
    """Human-friendly ticket number shown in the UI (internal id 1 -> IT-1001)."""
    return f"IT-{1000 + ticket_id}"


def _ticket(row: sqlite3.Row) -> dict:
    ticket = dict(row)
    for field in TICKET_JSON_FIELDS:
        ticket[field] = json.loads(ticket[field] or "[]")
    for field in ("early_warning", "early_warning_acknowledged", "details_locked"):
        ticket[field] = bool(ticket[field])
    ticket["code"] = ticket_code(ticket["id"])
    return ticket


def _message(row: sqlite3.Row) -> dict:
    message = dict(row)
    for field in MESSAGE_JSON_FIELDS:
        message[field] = json.loads(message[field] or "[]")
    message["simulated"] = bool(message["simulated"])
    return message


def _encode(changes: dict) -> dict:
    unknown = set(changes) - UPDATABLE_TICKET_FIELDS
    if unknown:
        raise ValueError(f"Unknown ticket fields: {sorted(unknown)}")
    values = {k: json.dumps(v) if k in TICKET_JSON_FIELDS else v for k, v in changes.items()}
    values["updated_at"] = now()
    return values


def log_event(conn, ticket_id: int, event_type: str, description: str, old=None, new=None, actor=None) -> None:
    conn.execute(
        "INSERT INTO ticket_events (ticket_id, event_type, description, old_value, new_value, actor, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", (ticket_id, event_type, description, old, new, actor, now()))


# ------------------------------------------------------------------ people

def list_employees() -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM employees ORDER BY id")]


def list_technicians() -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM technicians ORDER BY id")]


def get_employee(employee_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM employees WHERE id = ?", (employee_id,)).fetchone()
        return dict(row) if row else None


def get_technician(technician_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM technicians WHERE id = ?", (technician_id,)).fetchone()
        return dict(row) if row else None


# ------------------------------------------------------------------ tickets

def get_ticket(ticket_id: int, conn=None) -> dict | None:
    with use_connection(conn) as c:
        row = c.execute(_TICKET_SELECT + " WHERE t.id = ?", (ticket_id,)).fetchone()
        return _ticket(row) if row else None


def ticket_visitor(ticket_id: int) -> str | None:
    """The browser that created a ticket (None if there is no such ticket)."""
    with connect() as conn:
        row = conn.execute("SELECT visitor_id FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        return row[0] if row else None


def delete_tickets_older_than(days: int) -> int:
    """Housekeeping: remove tickets (and everything attached) not updated in `days` days."""
    cutoff = hours_ago(days * 24)
    with connect() as conn:
        ids = [r[0] for r in conn.execute("SELECT id FROM tickets WHERE updated_at < ?", (cutoff,))]
        for table in ("messages", "troubleshooting_steps", "ticket_events"):
            conn.executemany(f"DELETE FROM {table} WHERE ticket_id = ?", [(i,) for i in ids])
        conn.executemany("DELETE FROM tickets WHERE id = ?", [(i,) for i in ids])
        return len(ids)


def list_tickets(visitor_id: str | None = None) -> list[dict]:
    """Every ticket (technician portal), or one browser's tickets (chat history)."""
    with connect() as conn:
        if visitor_id:
            rows = conn.execute(_TICKET_SELECT + " WHERE t.visitor_id = ? ORDER BY t.updated_at DESC LIMIT 100",
                                (visitor_id,))
        else:
            rows = conn.execute(_TICKET_SELECT + " ORDER BY t.updated_at DESC LIMIT 500")
        return [_ticket(r) for r in rows]


def create_ticket(visitor_id: str, employee_id: int, description: str, *,
                  duplicate_window_seconds: int) -> tuple[int, bool]:
    """Create a ticket unless the same browser just submitted the same text.

    Runs in one write-locked transaction, so a double-click can't create two.
    Returns (ticket_id, created).
    """
    with immediate_transaction() as conn:
        recent = conn.execute(
            "SELECT id, original_description, created_at FROM tickets WHERE visitor_id = ? AND employee_id = ? "
            "ORDER BY id DESC LIMIT 1", (visitor_id, employee_id)).fetchone()
        cutoff = hours_ago(duplicate_window_seconds / 3600)
        if recent and recent["original_description"] == description and recent["created_at"] >= cutoff:
            return recent["id"], False
        ts = now()
        summary = description if len(description) <= 90 else description[:87].rstrip() + "..."
        cur = conn.execute(
            "INSERT INTO tickets (visitor_id, employee_id, summary, original_description, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)", (visitor_id, employee_id, summary, description, ts, ts))
        log_event(conn, cur.lastrowid, "created", "Ticket created.", None, "Open")
        return cur.lastrowid, True


def update_ticket(ticket_id: int, changes: dict, events: list[tuple] = (), conn=None) -> None:
    """Apply field changes and their event-log rows together."""
    values = _encode(changes)
    with use_connection(conn) as c:
        c.execute(f"UPDATE tickets SET {', '.join(f'{k} = ?' for k in values)} WHERE id = ?",
                  (*values.values(), ticket_id))
        for event in events:
            log_event(c, ticket_id, *event)


def transition(ticket_id: int, from_statuses, changes: dict, events: list[tuple] = (), *, conn=None) -> bool:
    """Compare-and-set update: applies only if the ticket is still in one of `from_statuses`.

    This makes every lifecycle change race-free: if a concurrent request already
    moved the ticket, nothing is written and False is returned.
    """
    values = _encode(changes)
    allowed = tuple(from_statuses)
    where = f"id = ? AND status IN ({', '.join('?' * len(allowed))})"
    with use_connection(conn) as c:
        cur = c.execute(f"UPDATE tickets SET {', '.join(f'{k} = ?' for k in values)} WHERE {where}",
                        (*values.values(), ticket_id, *allowed))
        if cur.rowcount != 1:
            return False
        for event in events:
            log_event(c, ticket_id, *event)
        return True


def tickets_due_for_auto_close() -> list[int]:
    with connect() as conn:
        rows = conn.execute("SELECT id FROM tickets WHERE status = 'Resolved' AND auto_close_at IS NOT NULL "
                            "AND auto_close_at <= ?", (now(),))
        return [r["id"] for r in rows]


def dashboard_stats(visitor_id: str | None = None) -> dict:
    """Technician dashboard metrics, counted from real records (one browser's)."""
    queries = {
        "open": "status NOT IN ('Resolved','Closed')",
        "critical": "priority = 'P1' AND status NOT IN ('Resolved','Closed')",
        "early_warnings": "early_warning = 1 AND early_warning_acknowledged = 0 AND status NOT IN ('Resolved','Closed')",
        "escalated": "status = 'Escalated'",
        "in_progress": "status = 'In Progress'",
        "resolved": "status IN ('Resolved','Closed')",
    }
    scope, args = (" AND visitor_id = ?", (visitor_id,)) if visitor_id else ("", ())
    with connect() as conn:
        return {name: conn.execute(f"SELECT COUNT(*) FROM tickets WHERE {where}{scope}", args).fetchone()[0]
                for name, where in queries.items()}


# ------------------------------------------------------------------ messages

def add_message(ticket_id: int, sender_type: str, sender_name: str, content: str, *,
                sources: list | None = None, suggested_replies: list | None = None,
                simulated: bool = False, conn=None) -> int:
    with use_connection(conn) as c:
        cur = c.execute(
            "INSERT INTO messages (ticket_id, sender_type, sender_name, content, sources, suggested_replies, "
            "simulated, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ticket_id, sender_type, sender_name, content, json.dumps(sources or []),
             json.dumps(suggested_replies or []), int(simulated), now()))
        c.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (now(), ticket_id))
        return cur.lastrowid


def get_messages(ticket_id: int, conn=None) -> list[dict]:
    with use_connection(conn) as c:
        return [_message(r) for r in c.execute("SELECT * FROM messages WHERE ticket_id = ? ORDER BY id",
                                               (ticket_id,))]


# ------------------------------------------------------------------ troubleshooting steps

def get_steps(ticket_id: int, conn=None) -> list[dict]:
    with use_connection(conn) as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM troubleshooting_steps WHERE ticket_id = ? ORDER BY id", (ticket_id,))]


def add_steps(ticket_id: int, agent: str, descriptions: list[str], conn=None) -> None:
    ts = now()
    with use_connection(conn) as c:
        c.executemany("INSERT INTO troubleshooting_steps (ticket_id, description, agent, created_at, updated_at) "
                      "VALUES (?, ?, ?, ?, ?)", [(ticket_id, d, agent, ts, ts) for d in descriptions])


def set_step_outcome(ticket_id: int, step_id: int, outcome: str) -> bool:
    """A technician marks a step's outcome. False if the step doesn't belong to this ticket."""
    with connect() as conn:
        cur = conn.execute("UPDATE troubleshooting_steps SET outcome = ?, updated_at = ? WHERE id = ? AND ticket_id = ?",
                           (outcome, now(), step_id, ticket_id))
        return cur.rowcount == 1


def update_step(ticket_id: int, step_id: int, requester_result: str, outcome: str, conn=None) -> bool:
    """Record a reported result. False if the step doesn't belong to this ticket."""
    with use_connection(conn) as c:
        cur = c.execute("UPDATE troubleshooting_steps SET requester_result = ?, outcome = ?, updated_at = ? "
                        "WHERE id = ? AND ticket_id = ?", (requester_result, outcome, now(), step_id, ticket_id))
        return cur.rowcount == 1


# ------------------------------------------------------------------ events and feed

def get_events(ticket_id: int) -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM ticket_events WHERE ticket_id = ? ORDER BY id",
                                              (ticket_id,))]


def add_event(ticket_id: int, event_type: str, description: str, *, actor: str | None = None, conn=None) -> None:
    with use_connection(conn) as c:
        log_event(c, ticket_id, event_type, description, actor=actor)
        c.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (now(), ticket_id))


# Ticket milestones shown in the live feed. Routine AI bookkeeping (triage, routing,
# status ticks) and chat messages are left out so the feed stays readable.
FEED_EVENTS = ("escalated", "early_warning", "technician_assigned", "technician_unassigned",
               "reopened", "resolution_confirmed", "closed")


def recent_activity(limit: int = 40, visitor_id: str | None = None) -> list[dict]:
    """Newest ticket milestones across all tickets (one browser's): the live feed."""
    scope, args = (" AND t.visitor_id = ?", (visitor_id,)) if visitor_id else ("", ())
    with connect() as conn:
        rows = conn.execute(
            f"""SELECT ev.id, ev.ticket_id, ev.event_type AS kind, ev.description AS text, ev.actor,
                       ev.created_at, t.priority, t.summary
                FROM ticket_events ev JOIN tickets t ON t.id = ev.ticket_id
                WHERE ev.event_type IN ({', '.join('?' * len(FEED_EVENTS))}){scope}
                ORDER BY ev.id DESC LIMIT ?""", (*FEED_EVENTS, *args, limit))
        return [{**dict(r), "code": ticket_code(r["ticket_id"])} for r in rows]


# ------------------------------------------------------------------ AI usage

def reserve_ai_reply(ip_hash: str, *, visitor_limit: int, window_hours: int,
                     global_limit: int, want_live: bool) -> tuple[int, bool] | None:
    """Atomically check the cost limits and claim one AI reply.

    Check and insert run in one write-locked transaction, so parallel requests
    can't all pass the check before any is counted. Failed AI calls keep their
    row, so they count too. A visitor_limit of 0 disables the per-visitor check.
    Returns (usage_id, live), or None if the visitor is over their limit.
    """
    with immediate_transaction() as conn:
        if visitor_limit > 0:
            used = conn.execute("SELECT COUNT(*) FROM ai_usage WHERE ip_hash = ? AND created_at >= ?",
                                (ip_hash, hours_ago(window_hours))).fetchone()[0]
            if used >= visitor_limit:
                return None
        live = want_live and conn.execute("SELECT COUNT(*) FROM ai_usage WHERE live = 1 AND created_at >= ?",
                                          (hours_ago(24),)).fetchone()[0] < global_limit
        cur = conn.execute("INSERT INTO ai_usage (ip_hash, live, created_at) VALUES (?, ?, ?)",
                           (ip_hash, int(live), now()))
        return cur.lastrowid, live


def release_ai_reply(usage_id: int) -> None:
    """Give back a reservation that never reached the model (e.g. the AI was busy)."""
    with connect() as conn:
        conn.execute("DELETE FROM ai_usage WHERE id = ?", (usage_id,))


def record_tokens(usage_id: int, input_tokens: int, output_tokens: int) -> None:
    with connect() as conn:
        conn.execute("UPDATE ai_usage SET input_tokens = ?, output_tokens = ? WHERE id = ?",
                     (input_tokens, output_tokens, usage_id))


def ai_replies_since(hours: float, ip_hash: str) -> int:
    with connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM ai_usage WHERE ip_hash = ? AND created_at >= ?",
                            (ip_hash, hours_ago(hours))).fetchone()[0]
