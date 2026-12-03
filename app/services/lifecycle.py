"""Ticket lifecycle transitions shared by requesters, technicians, and the AI.

Every transition is a compare-and-set (repository.transition), so concurrent
requests can never apply the same change twice or move a ticket along an
illegal path. Each function accepts an optional `conn` to join a larger transaction.
"""
import time

from app import config, rules
from app import repository as repo
from app.db import connect, now, seconds_from_now
from app.domain import FINISHED, WITH_HUMAN
from app.errors import Conflict
from app.services.common import require_ticket, state_lock


def _sources(target: str) -> tuple[str, ...]:
    """Statuses from which `target` may be reached."""
    return tuple(s for s, allowed in rules.TRANSITIONS.items() if target in allowed)


def escalate(ticket_id: int, reason: str, *, announce: bool = True, conn=None) -> bool:
    """Hand the ticket to the IT queue. Returns False (no duplicate) if a human already has it."""
    ticket = require_ticket(ticket_id, conn=conn)
    if ticket["status"] in WITH_HUMAN:
        return False
    if not rules.can_transition(ticket["status"], "Escalated"):
        raise Conflict(f"A {ticket['status'].lower()} ticket cannot be escalated.")
    with repo.use_connection(conn) as c:
        moved = repo.transition(
            ticket_id, [s for s in _sources("Escalated") if s not in WITH_HUMAN],
            {"status": "Escalated", "escalation_reason": reason, "escalated_at": now(), "auto_close_at": None},
            [("escalated", f"Escalated to the IT queue: {reason}", ticket["status"], "Escalated")], conn=c)
        if moved and announce:
            repo.add_message(ticket_id, "ai", assistant_name(ticket),
                             f"I've passed ticket **{ticket['code']}** to the IT team. A technician has been "
                             "notified and will respond here shortly. Feel free to add any details while you wait.",
                             conn=c)
    return moved


def assistant_name(ticket: dict) -> str:
    """The AI agent currently speaking for this ticket."""
    return rules.AGENT_LABELS.get(ticket["assigned_agent"] or "triage", rules.AGENT_LABELS["triage"])


def confirm_resolution(ticket_id: int, *, conn=None) -> None:
    """The requester confirmed the fix: thank them, and close automatically unless they write again."""
    ticket = require_ticket(ticket_id, conn=conn)
    if ticket["status"] in FINISHED:
        return
    with repo.use_connection(conn) as c:
        moved = repo.transition(
            ticket_id, _sources("Resolved"),
            {"status": "Resolved", "resolved_at": now(),
             "auto_close_at": seconds_from_now(config.AUTO_CLOSE_SECONDS),
             "resolution_summary": ticket["resolution_summary"] or "Requester confirmed the issue is resolved."},
            [("resolution_confirmed", "Requester confirmed the issue is resolved.", ticket["status"], "Resolved")],
            conn=c)
        if not moved:
            return
        text = ("Glad that fixed it, and thanks for letting us know! If there's anything else we can help with, "
                f"just type it now. Otherwise this ticket will close in {config.AUTO_CLOSE_SECONDS} seconds.")
        if ticket["technician_id"] or ticket["status"] in WITH_HUMAN:  # people are involved: the system speaks
            repo.add_message(ticket_id, "system", "System", text, conn=c)
        else:
            repo.add_message(ticket_id, "ai", assistant_name(ticket), text, conn=c)


def reopen(ticket: dict, *, conn=None) -> str | None:
    """The requester wrote again after resolution: reopen with whoever had it.

    Returns the new status, or None if the ticket was closed in the meantime.
    """
    new_status = "In Progress" if ticket["technician_id"] else "AI Troubleshooting"
    moved = repo.transition(ticket["id"], ["Resolved"],
                            {"status": new_status, "resolved_at": None, "auto_close_at": None},
                            [("reopened", "Requester reopened the ticket.", "Resolved", new_status)], conn=conn)
    return new_status if moved else None


def close(ticket_id: int, *, automatic: bool, extra_changes: dict | None = None,
          extra_events: list[tuple] = (), conn=None) -> None:
    """Resolved -> Closed. Any other edits submitted together are applied in the same step.

    Automatic closes never raise: if the requester reopened the ticket a moment
    earlier, the compare-and-set simply does nothing.
    """
    ticket = require_ticket(ticket_id, conn=conn)
    if ticket["status"] == "Closed":
        return
    if ticket["status"] != "Resolved" and not automatic:
        raise Conflict("Only resolved tickets can be closed.")
    description = ("Closed automatically after the requester confirmed the fix." if automatic
                   else "Closed by a technician.")
    with repo.use_connection(conn) as c:
        moved = repo.transition(
            ticket_id, ["Resolved"],
            {**(extra_changes or {}), "status": "Closed", "closed_at": now(), "auto_close_at": None},
            [*extra_events, ("closed", description, "Resolved", "Closed")], conn=c)
        if moved:
            repo.add_message(ticket_id, "system", "System",
                             f"Ticket **{ticket['code']}** is now **Closed**. Start a new chat any time you need help.",
                             conn=c)


_last_cleanup = 0.0


def remove_expired_tickets(force: bool = False) -> None:
    """Delete demo tickets nobody has touched in a while, at most once an hour."""
    global _last_cleanup
    if not force and time.monotonic() - _last_cleanup < 3600:
        return
    _last_cleanup = time.monotonic()
    repo.delete_tickets_older_than(config.TICKET_RETENTION_DAYS)


def close_due_tickets() -> None:
    """Close tickets whose auto-close countdown has passed.

    Called before reads, so no background scheduler is needed. The
    compare-and-set in close() makes concurrent calls harmless.
    """
    remove_expired_tickets()
    for ticket_id in repo.tickets_due_for_auto_close():
        # state_lock serializes with technician edits; close() is a compare-and-set.
        with state_lock(ticket_id), connect() as conn:
            close(ticket_id, automatic=True, conn=conn)
