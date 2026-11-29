"""Technician endpoints: the IT department's ticket management portal."""
from fastapi import APIRouter, Depends

from app.api.deps import technician_rate_limit
from app.schemas import DetailsUpdate, NoteRequest, StepUpdate, TechnicianMessageRequest, TechnicianRef, TicketUpdate
from app.services import details, technician, views

router = APIRouter(prefix="/api", tags=["technician"])
writes = [Depends(technician_rate_limit)]


@router.get("/tickets")
def list_tickets():
    return views.ticket_rows()


@router.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int):
    """Full ticket detail and structured handoff."""
    return views.technician_ticket(ticket_id)


@router.patch("/tickets/{ticket_id}", dependencies=writes)
def update_ticket(ticket_id: int, body: TicketUpdate):
    """Change priority, status, assigned tech (`null` unassigns), or the resolution summary."""
    sent = body.model_fields_set
    technician.update(
        ticket_id, priority=body.priority, status=body.status,
        technician_id=body.technician_id if "technician_id" in sent else technician.UNCHANGED,
        resolution_summary=body.resolution_summary if "resolution_summary" in sent else technician.UNCHANGED)
    return views.technician_ticket(ticket_id)


@router.put("/tickets/{ticket_id}/details", dependencies=writes)
def edit_details(ticket_id: int, body: DetailsUpdate):
    """Correct the requester & issue details. The AI stops updating them afterwards."""
    details.edit(ticket_id, body.technician_id, body.model_dump(exclude={"technician_id"}))
    return views.technician_ticket(ticket_id)


@router.patch("/tickets/{ticket_id}/steps/{step_id}", dependencies=writes)
def update_step(ticket_id: int, step_id: int, body: StepUpdate):
    """Mark a troubleshooting step as tried, successful, or not."""
    technician.set_step_outcome(ticket_id, step_id, body.technician_id, body.outcome)
    return views.technician_ticket(ticket_id)


@router.post("/tickets/{ticket_id}/claim", dependencies=writes)
def claim(ticket_id: int, body: TechnicianRef):
    technician.claim(ticket_id, body.technician_id)
    return views.technician_ticket(ticket_id)


@router.post("/tickets/{ticket_id}/acknowledge-warning", dependencies=writes)
def acknowledge_warning(ticket_id: int, body: TechnicianRef):
    technician.acknowledge_warning(ticket_id, body.technician_id)
    return views.technician_ticket(ticket_id)


@router.post("/tickets/{ticket_id}/notes", dependencies=writes)
def add_note(ticket_id: int, body: NoteRequest):
    technician.add_note(ticket_id, body.technician_id, body.note)
    return views.technician_ticket(ticket_id)


@router.post("/tickets/{ticket_id}/messages", dependencies=writes)
def send_message(ticket_id: int, body: TechnicianMessageRequest):
    """Reply to the requester; the message appears in their chat."""
    technician.send_message(ticket_id, body.technician_id, body.message)
    return views.technician_ticket(ticket_id)


@router.post("/tickets/{ticket_id}/typing", status_code=204)
def typing(ticket_id: int, body: TechnicianRef):
    """Heartbeat while a technician types a reply, shown to the requester."""
    technician.typing(ticket_id, body.technician_id)


@router.get("/dashboard")
def dashboard():
    """Ticket counts for the dashboard, calculated from the database."""
    return views.dashboard_stats()


@router.get("/feed")
def feed():
    """Recent activity across all tickets, newest first (the live feed)."""
    return views.activity_feed()
