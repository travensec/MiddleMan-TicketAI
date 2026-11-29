"""Deterministic business rules: the single source of truth for ticket behaviour.

The AI recommends; these rules decide. Priority floors, early warnings,
escalation and status transitions are enforced here in plain Python, so neither a
model response nor a user message can put a ticket into an invalid state.
"""
import re

from app.domain import AI_ACTIVE, STATUSES

# --- Priorities ---------------------------------------------------------------
# Shared with the AI prompts and the UI legend (served via /api/meta).
PRIORITY_LEVELS = {
    "P1": {"label": "Critical", "rank": 1,
           "description": "Security breach, ransomware, organization-wide outage, or a critical business system down."},
    "P2": {"label": "High", "rank": 2,
           "description": "One person completely unable to work, VPN down for a remote worker, or a department disrupted."},
    "P3": {"label": "Medium", "rank": 3,
           "description": "A real problem with a workaround, intermittent issues, or non-critical errors."},
    "P4": {"label": "Low", "rank": 4,
           "description": "Questions, routine requests, and minor inconveniences."},
}
EARLY_WARNING_PRIORITIES = {"P1", "P2"}

# --- Statuses -----------------------------------------------------------------
# Legal status changes. Anything else is rejected with HTTP 409.
TRANSITIONS = {
    "Open": {"AI Troubleshooting", "Escalated", "In Progress", "Resolved"},
    "AI Troubleshooting": {"Escalated", "In Progress", "Resolved"},
    "Escalated": {"In Progress", "Resolved"},
    "In Progress": {"Escalated", "Resolved"},
    "Resolved": {"Closed", "In Progress", "AI Troubleshooting"},  # reopen if the fix didn't hold
    "Closed": set(),                                              # final
}

FAILED_STEPS_BEFORE_ESCALATION = 4

AGENT_LABELS = {
    "triage": "Triage Assistant",
    "networking": "Networking Specialist",
    "software": "Software Specialist",
    "hardware": "Hardware Specialist",
    "security": "Security Specialist",
}


def rank(priority: str) -> int:
    return PRIORITY_LEVELS[priority]["rank"]


def higher_priority(a: str, b: str) -> str:
    return a if rank(a) <= rank(b) else b


def validate_priority(ai_priority: str, *, category: str, security_incident: bool,
                      affects_multiple_users: bool, blocks_essential_work: bool) -> str:
    """Raise the AI's suggested priority to the minimum the impact flags require."""
    priority = ai_priority
    if security_incident and category == "security":
        priority = higher_priority(priority, "P2")
    if affects_multiple_users or blocks_essential_work:
        priority = higher_priority(priority, "P2")
    return priority


def triage_priority(triage) -> str:
    """Validated priority for a TriageResult (the AI's suggestion plus impact floors)."""
    return validate_priority(triage.priority, category=triage.category,
                             security_incident=triage.security_incident,
                             affects_multiple_users=triage.affects_multiple_users,
                             blocks_essential_work=triage.blocks_essential_work)


def early_warning_reason(priority: str, category: str, *, security_incident: bool = False,
                         affects_multiple_users: bool = False, blocks_essential_work: bool = False) -> str | None:
    """A plain-language reason for P1/P2 tickets, or None when no warning is needed."""
    if priority not in EARLY_WARNING_PRIORITIES:
        return None
    reasons = [text for flag, text in (
        (security_incident, "possible security incident"),
        (affects_multiple_users, "multiple people affected"),
        (blocks_essential_work, "requester cannot do essential work"),
    ) if flag]
    level = PRIORITY_LEVELS[priority]["label"]
    detail = ", ".join(reasons) if reasons else f"{category} issue assessed as {level.lower()} impact"
    return f"{level} ({priority}) {category} issue: {detail}."


def requires_immediate_escalation(priority: str) -> bool:
    """Critical tickets go straight to a human; the AI gives only safe first steps."""
    return priority == "P1"


def can_transition(current: str, new: str) -> bool:
    return new == current or new in TRANSITIONS.get(current, set())


def technician_statuses(current: str) -> list[str]:
    """Statuses a technician may pick from the current one (never hands back to the AI)."""
    return [current] + [s for s in STATUSES if s in TRANSITIONS[current] and s not in AI_ACTIVE]


# --- Message heuristics (no AI needed) ----------------------------------------

_HUMAN_PATTERNS = [
    r"\b(talk|speak|chat)\s+(to|with)\s+(a\s+|an\s+|someone|somebody|real|human|person|live|it\s+tech)",
    r"\b(real|human|live)\s+(person|human|technician|tech|agent|support)\b",
    r"\bconnect\s+me\s+(to|with)\b",
    r"\b(need|want|get)\s+(a\s+|an\s+)?(human|technician|tech support|real person)\b",
    r"\bescalate\b",
    r"\b(stop|done|no more)\s+(troubleshooting|with\s+(the\s+)?(ai|bot))\b",
    r"\bi\s+don'?t\s+want\s+to\s+(troubleshoot|talk\s+to\s+(the\s+)?(ai|bot))\b",
]

_FIXED_PATTERNS = [
    r"\b(it'?s|it is|that|this|everything'?s?)\s+(fixed|working|resolved|solved)\b",
    r"\b(works|working)\s+(now|again)\b",
    r"\b(fixed|solved|resolved)\s+(it|the (problem|issue))\b",
    r"\bthat\s+(did it|worked|fixed it)\b",
    r"\b(problem|issue)\s+(is\s+)?(fixed|solved|resolved|gone)\b",
]
_NEGATION = re.compile(r"\b(not|n't|still|isn'?t|didn'?t|doesn'?t|won'?t|no longer works)\b", re.IGNORECASE)


def wants_human(text: str) -> bool:
    """Detect a request for a human without an AI call, so it works even if the AI is down."""
    lowered = text.lower()
    return any(re.search(p, lowered) for p in _HUMAN_PATTERNS)


def says_fixed(text: str) -> bool:
    """Fallback check (mock mode) for 'it works now' style messages."""
    lowered = text.lower()
    return any(re.search(p, lowered) for p in _FIXED_PATTERNS) and not _NEGATION.search(lowered)
