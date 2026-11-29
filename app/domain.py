"""Domain vocabulary: the one definition of every enumerated value.

API schemas, AI output schemas, and business rules all import from here.
(The SQLite CHECK constraints in app/db.py mirror these values.)
"""
from typing import Literal, get_args

Priority = Literal["P1", "P2", "P3", "P4"]
Status = Literal["Open", "AI Troubleshooting", "Escalated", "In Progress", "Resolved", "Closed"]
Category = Literal["networking", "software", "hardware", "security", "general"]
Specialist = Literal["networking", "software", "hardware", "security"]
StepOutcome = Literal["resolved", "not_resolved", "partially_helped", "not_attempted", "unknown"]

STATUSES: tuple[str, ...] = get_args(Status)
CATEGORIES: tuple[str, ...] = get_args(Category)

# Status groups used throughout the rules and services.
AI_ACTIVE = frozenset({"Open", "AI Troubleshooting"})   # the AI may reply
WITH_HUMAN = frozenset({"Escalated", "In Progress"})    # a technician owns the conversation
FINISHED = frozenset({"Resolved", "Closed"})
