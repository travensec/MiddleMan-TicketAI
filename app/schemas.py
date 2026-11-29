"""Request bodies accepted by the REST API (validated by FastAPI/Pydantic)."""
from pydantic import BaseModel, Field, field_validator

from app import config
from app.domain import Priority, Status, StepOutcome


def _clean(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Message cannot be empty.")
    if len(value) > config.MAX_MESSAGE_CHARS:
        raise ValueError(f"Message is longer than {config.MAX_MESSAGE_CHARS} characters.")
    return value


class _TextBody(BaseModel):
    """Base for bodies carrying user-written text in `message`."""
    message: str

    @field_validator("message")
    @classmethod
    def _validate_message(cls, value: str) -> str:
        return _clean(value)


class NewTicketRequest(_TextBody):
    employee_id: int = 1
    request_human: bool = False


class MessageRequest(_TextBody):
    pass


class TechnicianMessageRequest(_TextBody):
    technician_id: int


class EscalateRequest(BaseModel):
    reason: str = Field(default="Requester asked for a human technician.", max_length=500)


class TechnicianRef(BaseModel):
    """Identifies which (simulated) technician performs the action."""
    technician_id: int


class NoteRequest(BaseModel):
    technician_id: int
    note: str

    @field_validator("note")
    @classmethod
    def _validate_note(cls, value: str) -> str:
        return _clean(value)


class TicketUpdate(BaseModel):
    """Technician edits. Only the fields present in the request body change.

    `technician_id: null` unassigns the ticket (an omitted field leaves it alone).
    """
    priority: Priority | None = None
    status: Status | None = None
    technician_id: int | None = None
    resolution_summary: str | None = Field(default=None, max_length=2000)


class DetailsUpdate(TechnicianRef):
    """A technician's correction of the requester & issue details (locks out AI updates)."""
    operating_system: str = Field(default="", max_length=100)
    device_info: str = Field(default="", max_length=200)
    business_impact: str = Field(default="", max_length=300)
    error_messages: list[str] = Field(default_factory=list, max_length=15)
    symptoms: list[str] = Field(default_factory=list, max_length=15)

    @field_validator("error_messages", "symptoms")
    @classmethod
    def _clean_items(cls, items: list[str]) -> list[str]:
        return [i.strip()[:300] for i in items if i.strip()]


class StepUpdate(TechnicianRef):
    outcome: StepOutcome
