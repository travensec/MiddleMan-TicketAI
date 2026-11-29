"""Shared service-layer helpers: lookups and per-ticket locks."""
import threading
from collections import defaultdict

from app import repository as repo
from app.errors import Invalid, NotFound

# Two kinds of per-ticket lock:
# - processing_lock: held for a whole requester turn (which may wait on the AI),
#   so a double-click can't produce two replies. Acquired non-blocking (409 if busy).
# - state_lock: short, database-only critical sections. Technicians are never
#   blocked by a slow AI reply, and the AI applies its result under this lock
#   after re-checking that it is still allowed to.
_processing_locks: dict[int, threading.Lock] = defaultdict(threading.Lock)
_state_locks: dict[int, threading.Lock] = defaultdict(threading.Lock)
_guard = threading.Lock()


def processing_lock(ticket_id: int) -> threading.Lock:
    with _guard:
        return _processing_locks[ticket_id]


def state_lock(ticket_id: int) -> threading.Lock:
    with _guard:
        return _state_locks[ticket_id]


def require_ticket(ticket_id: int, conn=None) -> dict:
    ticket = repo.get_ticket(ticket_id, conn=conn)
    if not ticket:
        raise NotFound("Ticket not found.")
    return ticket


def require_owned_ticket(ticket_id: int, visitor_id: str) -> dict:
    """Requester actions only work on tickets created from the same browser."""
    ticket = require_ticket(ticket_id)
    if ticket["visitor_id"] != visitor_id:
        raise NotFound("Ticket not found.")  # don't reveal that it exists
    return ticket


def require_technician(technician_id: int) -> dict:
    technician = repo.get_technician(technician_id)
    if not technician:
        raise Invalid("Unknown technician.")
    return technician
