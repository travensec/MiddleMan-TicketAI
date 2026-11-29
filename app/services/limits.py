"""Cost and abuse protection for a public demo."""
import hashlib
import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager

from app import config
from app import repository as repo
from app.errors import RateLimited, Unavailable


def hash_ip(ip: str) -> str:
    """Visitor IPs are only ever stored as salted hashes."""
    return hashlib.sha256((config.IP_HASH_SALT + ip).encode()).hexdigest()


# ------------------------------------------------------------------ AI replies

def reserve_ai_reply(ip_hash: str) -> tuple[int, bool]:
    """Claim one AI reply against the cost limits. Returns (usage_id, live) or raises.

    `live` is False in mock mode or once the site-wide daily budget is used up,
    in which case the reply is simulated instead of failing.
    """
    reservation = repo.reserve_ai_reply(
        ip_hash, visitor_limit=config.DEMO_MESSAGE_LIMIT, window_hours=config.DEMO_WINDOW_HOURS,
        global_limit=config.GLOBAL_DAILY_AI_LIMIT, want_live=config.AI_MODE == "live")
    if reservation is None:
        raise RateLimited(f"Demo limit reached: {config.DEMO_MESSAGE_LIMIT} AI replies per "
                          f"{config.DEMO_WINDOW_HOURS} hours. You can still request a technician "
                          "or explore the Technician Portal.")
    return reservation


def visitor_usage(ip_hash: str) -> dict:
    enabled = config.DEMO_MESSAGE_LIMIT > 0
    used = repo.ai_replies_since(config.DEMO_WINDOW_HOURS, ip_hash) if enabled else 0
    return {"enabled": enabled, "limit": config.DEMO_MESSAGE_LIMIT,
            "remaining": max(0, config.DEMO_MESSAGE_LIMIT - used), "window_hours": config.DEMO_WINDOW_HOURS}


def release_ai_reply(reservation: tuple[int, bool]) -> None:
    """Refund a reservation that never reached the model."""
    repo.release_ai_reply(reservation[0])


# Each AI turn occupies a server worker thread while it waits on OpenAI. Capping
# concurrent turns keeps threads free, so technician pages stay responsive under load.
_ai_slots: threading.BoundedSemaphore | None = None
_ai_slots_lock = threading.Lock()


@contextmanager
def ai_slot():
    """Hold one concurrent-AI slot for the duration of the block, or fail fast with 503."""
    global _ai_slots
    with _ai_slots_lock:
        if _ai_slots is None:
            _ai_slots = threading.BoundedSemaphore(config.MAX_CONCURRENT_AI_TURNS)
        slots = _ai_slots
    if not slots.acquire(blocking=False):
        raise Unavailable("The AI assistant is busy right now. Please try again in a moment.")
    try:
        yield
    finally:
        slots.release()


# ------------------------------------------------------------------ write rate limits

_windows: dict[tuple[str, str], deque] = defaultdict(deque)
_windows_lock = threading.Lock()


def check_rate(bucket: str, ip_hash: str, per_hour: int) -> None:
    """In-memory sliding-window limit on write actions (the demo has no logins)."""
    now = time.monotonic()
    with _windows_lock:
        for key in [k for k, w in _windows.items() if not w or now - w[-1] > 3600]:
            del _windows[key]  # forget idle visitors so memory stays bounded
        window = _windows[(bucket, ip_hash)]
        while window and now - window[0] > 3600:
            window.popleft()
        if len(window) >= per_hour:
            raise RateLimited("Too many requests from this visitor. Please try again later.")
        window.append(now)
