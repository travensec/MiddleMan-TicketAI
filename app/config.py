"""Application settings, read once from environment variables (.env).

Every tunable value lives here so the rest of the code never touches os.environ.
"""
import os
import secrets

from dotenv import load_dotenv

load_dotenv()


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


_PLACEHOLDERS = {"", "your_api_key_here", "your_selected_model"}

# --- OpenAI -----------------------------------------------------------------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "").strip()
OPENAI_TIMEOUT_SECONDS = _float("OPENAI_TIMEOUT_SECONDS", 25)   # per model call (a turn makes up to 3)
MAX_OUTPUT_TOKENS = _int("MAX_OUTPUT_TOKENS", 4000)   # includes any reasoning tokens
MAX_WEB_SEARCHES = _int("MAX_WEB_SEARCHES", 1)        # per AI reply; each search adds several seconds
# Less model "thinking" means faster replies. "low" suits short help-desk answers; empty = the model's default.
# If the model doesn't support the setting, the app notices once and stops sending it.
REASONING_EFFORT = os.getenv("REASONING_EFFORT", "low").strip().lower()
HISTORY_MESSAGES = _int("HISTORY_MESSAGES", 12)       # recent messages sent to the model

KEY_CONFIGURED = OPENAI_API_KEY not in _PLACEHOLDERS and OPENAI_MODEL not in _PLACEHOLDERS

# "live" calls OpenAI; "mock" returns clearly labeled simulated replies. With no
# real key the app falls back to mock mode, so a fresh clone runs with zero setup.
AI_MODE = "live" if os.getenv("AI_MODE", "live").strip().lower() == "live" and KEY_CONFIGURED else "mock"

# Which assistant to run. 2 (default) adds the style guide, example replies, incident playbooks,
# and the company knowledge base. 1 is the original, kept so the benchmark can compare the two.
ASSISTANT_VERSION = 1 if os.getenv("ASSISTANT_VERSION", "2").strip() == "1" else 2

# --- Storage ----------------------------------------------------------------
DATABASE_PATH = os.getenv("DATABASE_PATH", "middleman.db")
SEED_DEMO_DATA = _bool("SEED_DEMO_DATA", False)       # example tickets on an empty database
# Each browser sees only its own tickets, in the chat and the Technician Portal, so every visitor starts
# with a blank site and clearing the browser's data starts over. Tickets untouched this long are deleted.
TICKET_RETENTION_DAYS = _int("TICKET_RETENTION_DAYS", 7)

# --- Ticket behaviour -------------------------------------------------------
AUTO_CLOSE_SECONDS = _int("AUTO_CLOSE_SECONDS", 30)   # after the requester confirms a fix
MAX_MESSAGE_CHARS = _int("MAX_MESSAGE_CHARS", 4000)

# --- Cost protection --------------------------------------------------------
# Per-visitor limit: 0 disables it (development). Set e.g. 20 for a public demo.
DEMO_MESSAGE_LIMIT = _int("DEMO_MESSAGE_LIMIT", 0)
DEMO_WINDOW_HOURS = _int("DEMO_WINDOW_HOURS", 24)
GLOBAL_DAILY_AI_LIMIT = _int("GLOBAL_DAILY_AI_LIMIT", 500)  # live replies/day, all visitors
TECH_ACTIONS_PER_HOUR = _int("TECH_ACTIONS_PER_HOUR", 120)        # technician write actions per visitor
REQUESTER_ACTIONS_PER_HOUR = _int("REQUESTER_ACTIONS_PER_HOUR", 120)  # chat write actions per visitor
MAX_CONCURRENT_AI_TURNS = _int("MAX_CONCURRENT_AI_TURNS", 8)        # keeps worker threads free

# --- Hosting ----------------------------------------------------------------
# Only behind a trusted reverse proxy: read the visitor IP from X-Forwarded-For.
TRUST_PROXY_HEADERS = _bool("TRUST_PROXY_HEADERS", False)
# Visitor IPs are stored only as salted hashes. Without a configured salt a
# random one is generated per run (visitor limits then reset on restart).
IP_HASH_SALT = os.getenv("IP_HASH_SALT", "").strip()
if IP_HASH_SALT in ("", "change_me_to_a_random_string"):
    IP_HASH_SALT = secrets.token_hex(16)
