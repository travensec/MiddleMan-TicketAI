"""Requester & issue details (OS, device, errors, symptoms, business impact).

The AI keeps these up to date from the conversation, including while a
technician owns the ticket. Once a technician edits them by hand, the ticket's
details are locked and the AI never overwrites them again.
"""
import logging

from app import config
from app import repository as repo
from app.ai import client, mock, prompts
from app.ai.client import AIError
from app.ai.schemas import DetailsResult
from app.db import connect
from app.errors import Conflict
from app.services.common import require_technician, require_ticket, state_lock

log = logging.getLogger("middleman.details")
SYSTEM_BUDGET_KEY = "system:details"  # background extraction counts toward the daily budget only


def merged_changes(ticket: dict, *, operating_system: str = "", device_info: str = "",
                   error_messages: list[str] = (), symptoms: list[str] = ()) -> dict:
    """Changes that add newly learned facts. Empty when the details are locked."""
    if ticket["details_locked"]:
        return {}
    changes = {"symptoms": _merge(ticket["symptoms"], symptoms),
               "error_messages": _merge(ticket["error_messages"], error_messages)}
    if operating_system.strip():
        changes["operating_system"] = operating_system.strip()[:100]
    if device_info.strip():
        changes["device_info"] = device_info.strip()[:200]
    return {k: v for k, v in changes.items() if v != ticket[k]}


def refresh_from_conversation(ticket_id: int) -> None:
    """Background task: re-read the requester's messages and fill in any new details."""
    ticket = repo.get_ticket(ticket_id)
    if not ticket or ticket["details_locked"] or ticket["status"] == "Closed":
        return
    said = [m["content"] for m in repo.get_messages(ticket_id) if m["sender_type"] == "requester"]
    reservation = repo.reserve_ai_reply(SYSTEM_BUDGET_KEY, visitor_limit=0, window_hours=24,
                                        global_limit=config.GLOBAL_DAILY_AI_LIMIT,
                                        want_live=config.AI_MODE == "live")
    try:
        if reservation and reservation[1]:
            found, _, tokens = client.call_model(prompts.DETAILS, "\n".join(f"REQUESTER: {m}" for m in said[-20:]),
                                                 DetailsResult, allow_search=False)
            repo.record_tokens(reservation[0], tokens["input"], tokens["output"])
        else:
            found = mock.details(said)
    except AIError as exc:  # details are a convenience: never surface this to anyone
        log.warning("Details extraction failed for ticket %s: %s", ticket_id, exc)
        return
    with state_lock(ticket_id), connect() as conn:
        ticket = require_ticket(ticket_id, conn=conn)  # fresh: a technician may have just locked them
        changes = merged_changes(ticket, operating_system=found.operating_system, device_info=found.device_info,
                                 error_messages=found.error_messages, symptoms=found.symptoms)
        if changes:
            repo.update_ticket(ticket_id, changes, conn=conn)


def edit(ticket_id: int, technician_id: int, fields: dict) -> None:
    """A technician corrects the details by hand. From now on the AI leaves them alone."""
    technician = require_technician(technician_id)
    with state_lock(ticket_id), connect() as conn:
        ticket = require_ticket(ticket_id, conn=conn)
        if ticket["status"] == "Closed":
            raise Conflict("Closed tickets cannot be changed.")
        changes = {k: v for k, v in fields.items() if v != ticket[k]}
        changes["details_locked"] = 1
        repo.update_ticket(ticket_id, changes, [("details_edited", "Issue details edited; AI updates paused.",
                                                 None, None, technician["name"])], conn=conn)


def _merge(old: list[str], new, limit: int = 15) -> list[str]:
    merged = list(old)
    known = {x.lower() for x in merged}
    for item in (str(i).strip()[:300] for i in new):
        if item and item.lower() not in known:
            known.add(item.lower())
            merged.append(item)
    return merged[-limit:]
