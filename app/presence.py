"""Live conversation activity: who is typing, and whether the AI is composing a reply.

Kept in memory because it is short-lived by nature (a few seconds). This assumes
a single server process, which is what the demo runs; a multi-instance deployment
would move this to a shared store such as Redis.
"""
import threading
import time
from contextlib import contextmanager

TYPING_TTL_SECONDS = 6  # a typing signal expires unless the client renews it

_lock = threading.Lock()
_typing: dict[tuple[int, str], tuple[float, str]] = {}  # (ticket, role) -> (expires_at, name)
_ai_busy: set[int] = set()


def mark_typing(ticket_id: int, role: str, name: str) -> None:
    """role is 'requester' or 'technician'."""
    with _lock:
        _typing[(ticket_id, role)] = (time.monotonic() + TYPING_TTL_SECONDS, name)


def clear_typing(ticket_id: int, role: str) -> None:
    with _lock:
        _typing.pop((ticket_id, role), None)


@contextmanager
def ai_responding(ticket_id: int):
    """Mark the AI as composing a reply for the duration of the block."""
    with _lock:
        _ai_busy.add(ticket_id)
    try:
        yield
    finally:
        with _lock:
            _ai_busy.discard(ticket_id)


def activity(ticket_id: int) -> dict:
    """Current activity for one ticket, e.g. {"requester_typing": "Marcus Lee", ...}."""
    now = time.monotonic()
    with _lock:
        for key in [k for k, (expires, _) in _typing.items() if expires < now]:
            del _typing[key]
        state = {"requester_typing": None, "technician_typing": None, "ai_responding": ticket_id in _ai_busy}
        for role in ("requester", "technician"):
            entry = _typing.get((ticket_id, role))
            if entry:
                state[f"{role}_typing"] = entry[1]
        return state


def active_ticket_ids() -> set[int]:
    """Tickets with any live activity right now (the dashboard's live dot)."""
    now = time.monotonic()
    with _lock:
        return {t for (t, _), (expires, _) in _typing.items() if expires >= now} | set(_ai_busy)
