"""Requester endpoints: the employee chat portal. Every route is scoped to the caller's browser."""
from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import JSONResponse

from app.api.deps import ip_hash, requester_rate_limit, visitor_id
from app.schemas import EscalateRequest, MessageRequest, NewTicketRequest
from app.services import details, limits, requester, views

router = APIRouter(prefix="/api/my-tickets", tags=["requester"])
writes = [Depends(requester_rate_limit)]


def _turn_response(outcome: dict, visitor: str, ip: str, created: bool = False) -> JSONResponse:
    """The updated conversation and remaining demo replies; 503 if the AI failed (the message is still saved)."""
    content = {"ticket": views.requester_ticket(outcome["ticket_id"], visitor), "usage": limits.visitor_usage(ip)}
    if outcome["ai_error"]:
        return JSONResponse(status_code=503, content={"detail": outcome["ai_error"], **content})
    return JSONResponse(status_code=201 if created else 200, content=content)


@router.get("")
def history(visitor: str = Depends(visitor_id)):
    """This browser's chat history."""
    return views.requester_history(visitor)


@router.post("", status_code=201, dependencies=writes)
def create_ticket(body: NewTicketRequest, visitor: str = Depends(visitor_id), ip: str = Depends(ip_hash)):
    """Open a ticket from the requester's first message."""
    outcome = requester.create_ticket(visitor, body.employee_id, body.message, body.request_human, ip)
    return _turn_response(outcome, visitor, ip, created=True)


@router.get("/{ticket_id}")
def get_ticket(ticket_id: int, visitor: str = Depends(visitor_id)):
    return views.requester_ticket(ticket_id, visitor)


@router.post("/{ticket_id}/messages", dependencies=writes)
def send_message(ticket_id: int, body: MessageRequest, background: BackgroundTasks,
                 visitor: str = Depends(visitor_id), ip: str = Depends(ip_hash)):
    outcome = requester.send_message(ticket_id, visitor, body.message, ip)
    if outcome.get("refresh_details"):  # after the response: the requester never waits on this
        background.add_task(details.refresh_from_conversation, ticket_id)
    return _turn_response(outcome, visitor, ip)


@router.post("/{ticket_id}/escalate", dependencies=writes)
def request_technician(ticket_id: int, body: EscalateRequest, visitor: str = Depends(visitor_id)):
    requester.request_technician(ticket_id, visitor, body.reason)
    return {"ticket": views.requester_ticket(ticket_id, visitor)}


@router.post("/{ticket_id}/resolve", dependencies=writes)
def confirm_fixed(ticket_id: int, visitor: str = Depends(visitor_id)):
    """The requester confirms the fix; the ticket closes automatically after a short countdown."""
    requester.confirm_fixed(ticket_id, visitor)
    return {"ticket": views.requester_ticket(ticket_id, visitor)}


@router.post("/{ticket_id}/typing", status_code=204)
def typing(ticket_id: int, visitor: str = Depends(visitor_id)):
    """Heartbeat while the requester types, so technicians see live activity."""
    requester.typing(ticket_id, visitor)
