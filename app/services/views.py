"""Read models: exactly what each portal receives. Internal fields never reach the wrong audience."""
from app import config, presence, rules
from app import repository as repo
from app.domain import AI_ACTIVE, CATEGORIES, FINISHED, STATUSES, WITH_HUMAN
from app.services import lifecycle, limits, requester
from app.services.common import require_owned_ticket, require_ticket

_PUBLIC_MESSAGE_FIELDS = ("id", "sender_type", "sender_name", "content", "sources", "simulated", "created_at")
_ROW_FIELDS = ("id", "code", "requester_name", "requester_department", "summary", "category", "priority",
               "status", "early_warning", "early_warning_acknowledged", "early_warning_reason",
               "technician_id", "technician_name", "resolution_summary", "created_at", "updated_at",
               "escalated_at", "closed_at")


def _public_message(message: dict) -> dict:
    return {k: message[k] for k in _PUBLIC_MESSAGE_FIELDS}


def _excerpt(text: str, limit: int = 140) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


# ------------------------------------------------------------------ shared

def meta(ip_hash: str) -> dict:
    """Reference data both portals need, so the UI never hardcodes business rules."""
    return {
        "ai_mode": config.AI_MODE,
        "employees": repo.list_employees(),
        "technicians": repo.list_technicians(),
        "priorities": rules.PRIORITY_LEVELS,
        "statuses": list(STATUSES),
        "status_groups": {"ai_active": sorted(AI_ACTIVE), "with_human": sorted(WITH_HUMAN),
                          "finished": sorted(FINISHED)},
        "categories": list(CATEGORIES),
        "agents": rules.AGENT_LABELS,
        "auto_close_seconds": config.AUTO_CLOSE_SECONDS,
        "phrases": {"ask_for_technician": requester.ASK_FOR_TECHNICIAN, "confirm_fixed": requester.CONFIRM_FIXED},
        "max_message_chars": config.MAX_MESSAGE_CHARS,
        "visitor_usage": limits.visitor_usage(ip_hash),
    }


# ------------------------------------------------------------------ requester portal

def requester_ticket(ticket_id: int, visitor_id: str) -> dict:
    """The requester's view of their own conversation."""
    lifecycle.close_due_tickets()
    t = require_owned_ticket(ticket_id, visitor_id)
    messages = repo.get_messages(ticket_id)
    last = messages[-1] if messages else None
    # Quick replies only make sense right after an AI message, while the AI is handling the ticket.
    suggestions = (last["suggested_replies"]
                   if last and last["sender_type"] == "ai" and t["status"] in AI_ACTIVE else [])
    activity = presence.activity(ticket_id)
    return {
        "id": t["id"], "code": t["code"], "status": t["status"], "summary": t["summary"],
        "assigned_agent": t["assigned_agent"], "technician_name": t["technician_name"],
        "auto_close_at": t["auto_close_at"], "created_at": t["created_at"], "updated_at": t["updated_at"],
        "messages": [_public_message(m) for m in messages],
        "suggested_replies": suggestions,
        "activity": {"technician_typing": activity["technician_typing"], "ai_responding": activity["ai_responding"]},
    }


def requester_history(visitor_id: str) -> list[dict]:
    lifecycle.close_due_tickets()
    return [{"id": t["id"], "code": t["code"], "summary": t["summary"], "status": t["status"],
             "updated_at": t["updated_at"]} for t in repo.list_tickets(visitor_id)]


# ------------------------------------------------------------------ technician portal

def ticket_rows(scope: str) -> list[dict]:
    """One browser's tickets, summarized for the dashboard and archive tables."""
    lifecycle.close_due_tickets()
    live = presence.active_ticket_ids()
    return [{**{k: t[k] for k in _ROW_FIELDS},
             "description_excerpt": _excerpt(t["original_description"]),
             "live": t["id"] in live} for t in repo.list_tickets(scope)]


def technician_ticket(ticket_id: int) -> dict:
    """Full ticket detail and structured handoff for technicians."""
    lifecycle.close_due_tickets()
    ticket = require_ticket(ticket_id)
    ticket.pop("visitor_id", None)  # never expose another browser's ID
    messages = repo.get_messages(ticket_id)
    events = repo.get_events(ticket_id)
    ticket.update(
        messages=[_public_message(m) for m in messages],
        steps=repo.get_steps(ticket_id),
        events=[e for e in events if e["event_type"] != "note"],
        notes=[{"id": e["id"], "author": e["actor"] or "", "text": e["description"], "created_at": e["created_at"]}
               for e in events if e["event_type"] == "note"],
        allowed_statuses=[s for s in rules.technician_statuses(ticket["status"])
                          if s != "In Progress" or ticket["technician_id"]],
        activity=presence.activity(ticket_id),
    )
    return ticket


def dashboard_stats(scope: str) -> dict:
    lifecycle.close_due_tickets()
    return repo.dashboard_stats(scope)


def activity_feed(scope: str) -> list[dict]:
    lifecycle.close_due_tickets()
    return repo.recent_activity(visitor_id=scope)
