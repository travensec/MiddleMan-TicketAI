"""Structured outputs the AI agents must return.

These Pydantic models are sent to OpenAI as strict JSON schemas, and the reply
is validated against them again on our side before anything is used.
"""
from typing import Literal

from pydantic import BaseModel, Field

from app.ai.playbooks import PlaybookId
from app.domain import Category, Priority, Specialist, StepOutcome


def _suggested_replies():
    return Field(description="Exactly 3 short replies (under 60 characters) the requester is likely to send "
                             "next, written in their voice, e.g. 'That fixed it' or 'I see error 0x80070005'. "
                             "Never offer to contact a technician.")


def _confirmed_fixed():
    return Field(description="True ONLY if the requester's latest message clearly says the problem is now fixed "
                             "or working. False if unsure, partially fixed, or they only say they will try something.")


class TriageResult(BaseModel):
    category: Category
    priority: Priority
    summary: str = Field(description="A short ticket title (max 10 words), e.g. 'Outlook crashes on launch'.")
    missing_information: list[str] = Field(description="Key diagnostic facts not yet known.")
    clarifying_question: str = Field(description="If category is 'general' because the issue is unclear, one "
                                                 "short question to ask. Otherwise an empty string.")
    security_incident: bool = Field(description="Possible account compromise, malware, ransomware, phishing "
                                                "that was acted on, or a lost/stolen device.")
    affects_multiple_users: bool
    blocks_essential_work: bool
    routing_explanation: str = Field(description="Short internal note on why this category and priority.")
    requester_confirmed_fixed: bool = _confirmed_fixed()
    suggested_replies: list[str] = _suggested_replies()


class StepUpdate(BaseModel):
    step_id: int = Field(description="ID of an existing troubleshooting step.")
    requester_result: str = Field(description="What the requester reported, in their own terms.")
    outcome: StepOutcome


class SpecialistResult(BaseModel):
    reply: str = Field(description="Message shown to the requester. Markdown allowed.")
    reroute_to: Literal["none"] | Specialist = Field(
        description="Another specialist if the issue clearly belongs to them, otherwise 'none'.")
    requester_confirmed_fixed: bool = _confirmed_fixed()
    diagnostic_summary: str = Field(description="Concise technician-facing summary of the issue so far.")
    potential_causes: list[str] = Field(description="Suspected causes. Hypotheses, not confirmed facts.")
    new_steps: list[str] = Field(description="Troubleshooting steps recommended in THIS reply only.")
    step_updates: list[StepUpdate] = Field(description="Results the requester just reported for earlier steps.")
    symptoms: list[str] = Field(description="Symptoms the requester has confirmed.")
    error_messages: list[str] = Field(description="Exact error messages or codes the requester provided.")
    device_info: str = Field(description="Device make/model if the requester stated it, else empty string.")
    operating_system: str = Field(description="OS if the requester stated it, else empty string.")
    recommended_next_steps: list[str] = Field(description="What a human technician should check next.")
    suggested_priority: Priority
    escalation_recommended: bool = Field(description="True only if safe troubleshooting is exhausted or "
                                                     "admin, physical, or specialist work is required.")
    escalation_reason: str = Field(description="Why escalation is recommended, else empty string.")
    suggested_replies: list[str] = _suggested_replies()


class TriageResultV2(TriageResult):
    """Version 2 triage: also picks an incident playbook (app/ai/playbooks.py)."""
    playbook: PlaybookId = Field(description="The matching playbook id from the list, or 'none'.")


class SpecialistResultV2(SpecialistResult):
    """Version 2 specialist: reports which playbook points its reply covered."""
    playbook_points_covered: list[int] = Field(
        description="Numbers of the PLAYBOOK points the reply covers. Empty list if there is no playbook.")
    playbook_points_not_applicable: list[int] = Field(
        description="Numbers of PLAYBOOK points left out because they clearly don't fit this situation (they "
                    "would be unsafe here, or concern someone else's account or device). Usually empty.")


class DetailsResult(BaseModel):
    """Requester-provided facts pulled from a conversation (used while a technician owns the ticket)."""
    operating_system: str = Field(description="OS the requester stated, else empty string.")
    device_info: str = Field(description="Device make/model the requester stated, else empty string.")
    error_messages: list[str] = Field(description="Exact error messages or codes the requester provided.")
    symptoms: list[str] = Field(description="Symptoms the requester has described.")
