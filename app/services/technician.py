"""Actions taken by IT technicians in the Technician Portal.

Every write runs under the ticket's short state_lock, so technician actions
serialize with each other and with the AI applying a reply, but never wait on
a slow model call.
"""
from app import presence, rules
from app import repository as repo
from app.db import connect, now
from app.domain import AI_ACTIVE
from app.errors import Conflict, Invalid, NotFound
from app.services import lifecycle
from app.services.common import require_technician, require_ticket, state_lock

UNCHANGED = object()  # sentinel: "field not sent" (distinct from None, which means "unassign")


def _write(ticket: dict, changes: dict, events: list, conn) -> None:
    """Apply changes only if the ticket's status is still what this request saw.

    Defense in depth on top of state_lock: any status change since the read makes
    the write fail with 409 instead of, say, resurrecting a just-closed ticket.
    """
    if not repo.transition(ticket["id"], [ticket["status"]], changes, events, conn=conn):
        raise Conflict("The ticket changed while you were editing it. Please try again.")


def claim(ticket_id: int, technician_id: int) -> None:
    technician = require_technician(technician_id)
    with state_lock(ticket_id), connect() as conn:
        _assign(require_ticket(ticket_id, conn=conn), technician, claimed=True, conn=conn)


def update(ticket_id: int, *, priority: str | None = None, status: str | None = None,
           technician_id=UNCHANGED, resolution_summary=UNCHANGED) -> None:
    """Apply a technician's edits atomically. Only the arguments provided change."""
    technician = require_technician(technician_id) if technician_id not in (UNCHANGED, None) else None
    with state_lock(ticket_id), connect() as conn:
        ticket = require_ticket(ticket_id, conn=conn)
        if ticket["status"] == "Closed":
            raise Conflict("Closed tickets cannot be changed.")

        if technician_id is not UNCHANGED and technician_id != ticket["technician_id"]:
            if technician is None:
                _unassign(ticket, conn)
            else:
                _assign(ticket, technician, claimed=False, conn=conn)
            ticket = require_ticket(ticket_id, conn=conn)

        changes, events = {}, []
        if priority and priority != ticket["priority"]:
            changes["priority"] = priority
            events.append(("priority_changed", f"Priority set to {priority} by a technician.",
                           ticket["priority"], priority))
        if resolution_summary is not UNCHANGED:
            changes["resolution_summary"] = (resolution_summary or "").strip() or None

        if status == "Escalated" and ticket["technician_id"]:
            # Escalating means "back to the IT queue": the current technician lets it go.
            _unassign(ticket, conn)
            ticket = require_ticket(ticket_id, conn=conn)
            status = None if ticket["status"] == "Escalated" else status

        if status == "Closed" and ticket["status"] != "Closed":
            # Closing is final, so every other edit in this request is applied in the same step.
            lifecycle.close(ticket_id, automatic=False, extra_changes=changes, extra_events=events, conn=conn)
            return
        if status and status != ticket["status"]:
            _plan_status(ticket, status, changes, events)
        if changes:
            _write(ticket, changes, events, conn)
        if changes.get("status") == "Resolved":
            repo.add_message(ticket_id, "system", "System",
                             "The IT department marked this ticket **Resolved**. Reply here if the problem comes back.",
                             conn=conn)


def acknowledge_warning(ticket_id: int, technician_id: int) -> None:
    technician = require_technician(technician_id)
    with state_lock(ticket_id):
        ticket = require_ticket(ticket_id)
        if not ticket["early_warning"]:
            raise Conflict("This ticket has no early warning.")
        if not ticket["early_warning_acknowledged"]:
            repo.update_ticket(ticket_id, {"early_warning_acknowledged": 1},
                               [("early_warning_acknowledged",
                                 f"Early warning acknowledged by {technician['name']}.", None, None)])


def add_note(ticket_id: int, technician_id: int, note: str) -> None:
    technician = require_technician(technician_id)
    require_ticket(ticket_id)
    repo.add_event(ticket_id, "note", note, actor=technician["name"])


def send_message(ticket_id: int, technician_id: int, message: str) -> None:
    """Reply to the requester. Replying takes ownership, so the AI goes quiet."""
    technician = require_technician(technician_id)
    with state_lock(ticket_id), connect() as conn:
        ticket = require_ticket(ticket_id, conn=conn)
        if ticket["status"] == "Closed":
            raise Conflict("This ticket is closed.")
        if ticket["technician_id"] and ticket["technician_id"] != technician_id:
            raise Conflict(f"This ticket is assigned to {ticket['technician_name']}.")
        if ticket["status"] != "Resolved":
            _assign(ticket, technician, claimed=True, conn=conn)
        presence.clear_typing(ticket_id, "technician")
        repo.add_message(ticket_id, "technician", technician["name"], message, conn=conn)


def set_step_outcome(ticket_id: int, step_id: int, technician_id: int, outcome: str) -> None:
    """Tick a troubleshooting step as tried / didn't work.

    Deliberately not logged: ticking boxes is a technician's working state,
    not a ticket milestone, and would flood the activity history.
    """
    require_technician(technician_id)
    if require_ticket(ticket_id)["status"] == "Closed":
        raise Conflict("Closed tickets cannot be changed.")
    if not repo.set_step_outcome(ticket_id, step_id, outcome):
        raise NotFound("Troubleshooting step not found.")


def typing(ticket_id: int, technician_id: int) -> None:
    technician = require_technician(technician_id)
    if require_ticket(ticket_id)["status"] != "Closed":
        presence.mark_typing(ticket_id, "technician", technician["name"])


# ------------------------------------------------------------------ internals

def _assign(ticket: dict, technician: dict, *, claimed: bool, conn) -> None:
    """Give the ticket to a technician and start work on it (no-op if already theirs)."""
    if ticket["status"] in ("Resolved", "Closed"):
        raise Conflict("Resolved or closed tickets cannot be assigned.")
    if claimed and ticket["technician_id"] and ticket["technician_id"] != technician["id"]:
        raise Conflict(f"Already claimed by {ticket['technician_name']}.")
    if ticket["technician_id"] == technician["id"] and ticket["status"] == "In Progress":
        return
    verb = "Claimed by" if claimed else "Assigned to"
    changes = {"technician_id": technician["id"], "auto_close_at": None}
    events = [("technician_assigned", f"{verb} {technician['name']}.", ticket["technician_name"], technician["name"])]
    if ticket["status"] != "In Progress":
        changes["status"] = "In Progress"
        changes["escalated_at"] = ticket["escalated_at"] or now()
        events.append(("status_changed", "A technician started work.", ticket["status"], "In Progress"))
    if ticket["early_warning"] and not ticket["early_warning_acknowledged"]:
        changes["early_warning_acknowledged"] = 1
        events.append(("early_warning_acknowledged", f"Early warning acknowledged by {technician['name']}.",
                       None, None))
    _write(ticket, changes, events, conn)
    if ticket["technician_id"] != technician["id"]:
        repo.add_message(ticket["id"], "system", "System",
                         f"**{technician['name']}** from IT has joined and is now handling this ticket.", conn=conn)


def _unassign(ticket: dict, conn) -> None:
    """Return the ticket to the IT queue."""
    if not ticket["technician_id"]:
        return
    back_to_queue = ticket["status"] == "In Progress"
    changes = {"technician_id": None, **({"status": "Escalated"} if back_to_queue else {})}
    events = [("technician_unassigned", f"{ticket['technician_name']} was unassigned.", ticket["technician_name"], None)]
    if back_to_queue:
        events.append(("status_changed", "Returned to the IT queue.", "In Progress", "Escalated"))
    _write(ticket, changes, events, conn)
    if back_to_queue:
        repo.add_message(ticket["id"], "system", "System",
                         "Your ticket is back in the IT queue. The next available technician will pick it up.",
                         conn=conn)


def _plan_status(ticket: dict, new: str, changes: dict, events: list) -> None:
    """Validate a technician's status change and add it to the pending changes."""
    if new in AI_ACTIVE:
        raise Conflict("Technicians cannot hand a ticket back to the AI.")
    if not rules.can_transition(ticket["status"], new):
        raise Conflict(f"Cannot change status from {ticket['status']} to {new}.")
    if new == "Resolved" and not (changes.get("resolution_summary") or ticket["resolution_summary"]):
        raise Invalid("Add a resolution summary before resolving the ticket.")
    if new == "In Progress" and not ticket["technician_id"]:
        raise Invalid("Assign a technician before setting In Progress.")
    changes.update(status=new, auto_close_at=None)
    if new == "Escalated":
        changes["escalated_at"] = now()
        changes["escalation_reason"] = ticket["escalation_reason"] or "Escalated by a technician."
    elif new == "Resolved":
        changes["resolved_at"] = now()
    events.append(("status_changed", f"Status changed to {new} by a technician.", ticket["status"], new))
