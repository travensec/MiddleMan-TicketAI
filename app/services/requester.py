"""Actions taken by the requester (the employee who needs help) in the chat portal."""
from app import presence, rules
from app import repository as repo
from app.db import connect
from app.domain import AI_ACTIVE, FINISHED, WITH_HUMAN
from app.errors import Conflict, Invalid
from app.services import ai_turn, lifecycle, limits
from app.services.common import processing_lock, require_owned_ticket, require_ticket, state_lock

DUPLICATE_WINDOW_SECONDS = 15


def create_ticket(visitor_id: str, employee_id: int, message: str, request_human: bool, ip_hash: str) -> dict:
    """Open a ticket from the first message. Returns {"ticket_id", "ai_error"}."""
    employee = repo.get_employee(employee_id)
    if not employee:
        raise Invalid("Unknown employee.")
    human = request_human or rules.wants_human(message)
    reservation = None if human else limits.reserve_ai_reply(ip_hash)  # fail before creating anything

    ticket_id, created = repo.create_ticket(visitor_id, employee_id, message,
                                            duplicate_window_seconds=DUPLICATE_WINDOW_SECONDS)
    if not created:  # a double-submit of the same first message: give the reservation back
        if reservation:
            limits.release_ai_reply(reservation)
        return {"ticket_id": ticket_id, "ai_error": None}
    message_id = repo.add_message(ticket_id, "requester", employee["name"], message)

    if human:
        lifecycle.escalate(ticket_id, "Requester asked for a technician before AI troubleshooting.",
                           announce=False)
        repo.add_message(ticket_id, "ai", rules.AGENT_LABELS["triage"],
                         f"I've created ticket **{repo.ticket_code(ticket_id)}** and sent it straight to the IT "
                         "team. A technician has been notified and will respond here shortly. If you haven't "
                         "yet, briefly describe the problem so they can get started.")
        return {"ticket_id": ticket_id, "ai_error": None}

    with processing_lock(ticket_id):
        return {"ticket_id": ticket_id, "ai_error": ai_turn.run(ticket_id, message, message_id, reservation)}


def send_message(ticket_id: int, visitor_id: str, message: str, ip_hash: str) -> dict:
    """Add a requester message. The AI replies if it is still handling the ticket."""
    require_owned_ticket(ticket_id, visitor_id)
    lock = processing_lock(ticket_id)
    if not lock.acquire(blocking=False):
        raise Conflict("Your previous message is still being processed.")
    try:
        lifecycle.close_due_tickets()
        human = rules.wants_human(message)
        with state_lock(ticket_id):
            ticket = require_owned_ticket(ticket_id, visitor_id)  # fresh read: decisions use current state
            if ticket["status"] == "Closed":
                raise Conflict("This ticket is closed. Please start a new chat.")
            ai_will_reply = (not human and not ticket["technician_id"]
                             and (ticket["status"] in AI_ACTIVE or ticket["status"] == "Resolved"))
            reservation = limits.reserve_ai_reply(ip_hash) if ai_will_reply else None  # may raise 429
            status = ticket["status"]
            if status == "Resolved":  # writing during/after the countdown reopens the ticket
                status = lifecycle.reopen(ticket)
                if status is None:
                    if reservation:
                        limits.release_ai_reply(reservation)
                    raise Conflict("This ticket was just closed. Please start a new chat.")
            presence.clear_typing(ticket_id, "requester")
            message_id = repo.add_message(ticket_id, "requester", ticket["requester_name"], message)
            if human and status in AI_ACTIVE:
                lifecycle.escalate(ticket_id, "Requester asked for a technician.")
        if ai_will_reply:
            return {"ticket_id": ticket_id, "ai_error": ai_turn.run(ticket_id, message, message_id, reservation)}
        # Escalated, or a technician owns the conversation: the AI only keeps the details up to date.
        return {"ticket_id": ticket_id, "ai_error": None, "refresh_details": not human}
    finally:
        lock.release()


# Text posted on the requester's behalf when they use a button, so the
# conversation reads naturally, exactly as if they had typed it.
ASK_FOR_TECHNICIAN = "I'd like to talk to an IT technician."
CONFIRM_FIXED = "My issue is resolved."


def request_technician(ticket_id: int, visitor_id: str, reason: str) -> None:
    require_owned_ticket(ticket_id, visitor_id)
    # state_lock, not processing_lock: asking for a human never waits on a slow AI reply.
    with state_lock(ticket_id), connect() as conn:
        ticket = require_ticket(ticket_id, conn=conn)
        if ticket["status"] in WITH_HUMAN or ticket["status"] == "Closed":
            return
        repo.add_message(ticket_id, "requester", ticket["requester_name"], ASK_FOR_TECHNICIAN, conn=conn)
        lifecycle.escalate(ticket_id, reason, conn=conn)


def confirm_fixed(ticket_id: int, visitor_id: str) -> None:
    require_owned_ticket(ticket_id, visitor_id)
    with state_lock(ticket_id), connect() as conn:
        ticket = require_ticket(ticket_id, conn=conn)
        if ticket["status"] in FINISHED:
            return
        repo.add_message(ticket_id, "requester", ticket["requester_name"], CONFIRM_FIXED, conn=conn)
        lifecycle.confirm_resolution(ticket_id, conn=conn)


def typing(ticket_id: int, visitor_id: str) -> None:
    ticket = require_owned_ticket(ticket_id, visitor_id)
    if ticket["status"] != "Closed":
        presence.mark_typing(ticket_id, "requester", ticket["requester_name"])
