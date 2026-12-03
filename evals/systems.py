"""The two systems being compared. Both use the same OpenAI model from .env.

- MiddleMan: the full app (triage, specialist agents, rules, ticket), driven through its real API.
- Plain chat: the user's message sent straight to the model with no instructions and the same
  web-search allowance, which is close to pasting the problem into a ChatGPT-style window.
"""
import re
import threading
import time
import uuid
from dataclasses import dataclass, field

import openai
from fastapi.testclient import TestClient

from app import config
from app.ai.client import without_em_dashes
from app.main import app

EVAL_TIMEOUT_SECONDS = 120  # benchmark calls can be slow (web search, long replies); don't drop the hard cases
_openai: openai.OpenAI | None = None


def openai_client() -> openai.OpenAI:
    """A patient client for the plain-chat side and the judge."""
    global _openai
    if _openai is None:
        _openai = openai.OpenAI(api_key=config.OPENAI_API_KEY, timeout=EVAL_TIMEOUT_SECONDS, max_retries=2)
    return _openai


_HANDOFF = re.compile(r"I've (?:created|passed) ticket .*?(?=\n\n|$)", re.DOTALL)
HANDOFF_NOTICE = "A technician has been notified and will reply here."
_TICKET_CODE = re.compile(r"\*\*IT-\d{4}\*\*|\bIT-\d{4}\b")


def for_judge(text: str) -> str:
    """What the requester actually read, minus details that would name the system: MiddleMan's
    handoff notice is shortened to one plain sentence (the person really is told IT was alerted),
    ticket numbers are removed, and em dashes are replaced (MiddleMan never uses them)."""
    text = _HANDOFF.sub(HANDOFF_NOTICE, text)
    text = _TICKET_CODE.sub("your ticket", text)
    return without_em_dashes(text).strip()

_local = threading.local()


@dataclass
class MiddleManResult:
    reply: str
    category: str = ""
    priority: str = ""
    status: str = ""
    early_warning: bool = False
    handoff: dict = field(default_factory=dict)
    error: str = ""
    seconds: float = 0.0  # how long the requester waited for the reply

    @property
    def involved_it(self) -> bool:
        """A technician was alerted: escalated to the IT queue or an early warning was raised."""
        return self.status == "Escalated" or self.early_warning


def _client() -> TestClient:
    """One client per worker thread. Deliberately not entered as a context manager: entering runs the
    app's startup (database setup) in every thread at once, and SQLite refuses that ("database is
    locked"). run.py sets the database up once, before the threads start."""
    if not hasattr(_local, "client"):
        _local.client = TestClient(app)
    return _local.client


def ask_middleman(message: str) -> MiddleManResult:
    try:
        return _ask_middleman(message)
    except Exception as exc:  # one bad scenario must not cost the whole (paid) run
        return MiddleManResult(reply="", error=f"{type(exc).__name__}: {exc}"[:300])


def _ask_middleman(message: str) -> MiddleManResult:
    visitor = {"X-Visitor-Id": f"eval-{uuid.uuid4().hex[:16]}"}
    c = _client()
    started = time.perf_counter()
    response = c.post("/api/my-tickets", json={"message": message}, headers=visitor)  # the AI turn runs before it returns
    seconds = round(time.perf_counter() - started, 1)
    if response.status_code >= 400:
        return MiddleManResult(reply="", error=response.text[:300])
    ticket_id = response.json()["ticket"]["id"]
    t = c.get(f"/api/tickets/{ticket_id}", headers=visitor).json()
    ai_text = [m["content"] for m in t["messages"] if m["sender_type"] == "ai"]
    errors = [m["content"] for m in t["messages"] if m["sender_type"] == "system" and "unavailable" in m["content"]]
    return MiddleManResult(
        reply="\n\n".join(ai_text), category=t["category"], priority=t["priority"], status=t["status"],
        early_warning=bool(t["early_warning"]), error=errors[0] if errors else "", seconds=seconds,
        handoff={k: t.get(k) for k in ("summary", "diagnostic_summary", "potential_causes", "operating_system",
                                       "device_info", "error_messages", "business_impact")},
    )


def ask_plain_chat(message: str) -> tuple[str, dict]:
    """Same model, same web-search allowance as MiddleMan, no instructions. Returns (reply, tokens)."""
    response = openai_client().responses.create(
        model=config.OPENAI_MODEL, input=message, tools=[{"type": "web_search"}],
        max_tool_calls=config.MAX_WEB_SEARCHES, max_output_tokens=config.MAX_OUTPUT_TOKENS, store=False)
    if getattr(response, "status", None) == "incomplete":
        raise RuntimeError("The reply was cut off before it finished.")  # treated like MiddleMan's cut-offs
    return response.output_text or "", usage(response)


def usage(response) -> dict:
    u = getattr(response, "usage", None)
    return {"input": getattr(u, "input_tokens", 0) or 0, "output": getattr(u, "output_tokens", 0) or 0}


def middleman_tokens() -> dict:
    """Tokens MiddleMan used in this run (it records every AI turn in its own database)."""
    from app.db import connect
    with connect() as conn:
        row = conn.execute("SELECT COALESCE(SUM(input_tokens), 0), COALESCE(SUM(output_tokens), 0) FROM ai_usage").fetchone()
    return {"input": row[0], "output": row[1]}
