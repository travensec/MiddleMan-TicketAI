"""One AI turn: build context, run the agent workflow, then validate and apply its result.

The AI recommends and analyzes; this module (with app/rules.py) validates and
executes. Model output reaches the database only through whitelisted,
length-limited fields, in a single transaction, and only if the ticket is still
the AI's to answer when the reply arrives.
"""
from dataclasses import dataclass, field

from app import config, presence, rules
from app import repository as repo
from app.ai import playbooks, workflow
from app.ai.client import AIError
from app.ai.schemas import SpecialistResult, TriageResult
from app.db import connect, now
from app.domain import AI_ACTIVE
from app.errors import Unavailable
from app.services import details, lifecycle, limits
from app.services.common import require_ticket, state_lock


def run(ticket_id: int, latest: str, message_id: int, reservation: tuple[int, bool]) -> str | None:
    """Generate and apply the AI reply to the requester's latest message.

    Returns None on success, or a user-safe error if the AI failed. The
    requester's message stays saved either way.
    """
    usage_id, live = reservation
    ticket = require_ticket(ticket_id)
    steps = repo.get_steps(ticket_id)
    history = [m for m in repo.get_messages(ticket_id) if m["id"] != message_id]
    state = workflow.WorkflowState(
        context=_build_context(ticket, history, steps, latest),
        latest_message=latest, steps=steps, live=live,
        needs_triage=ticket["assigned_agent"] is None or ticket["category"] == "general",
        agent=ticket["assigned_agent"] or "", critical=ticket["priority"] == "P1",
        reroutes=0, rerouted_from=[], sources=[], tokens={"input": 0, "output": 0},
        version=config.ASSISTANT_VERSION, summary=ticket["summary"] or "",
    )
    try:
        with limits.ai_slot(), presence.ai_responding(ticket_id):
            result = workflow.run(state)
    except (AIError, Unavailable) as exc:  # AI failed or too busy: keep the message, offer a human
        if isinstance(exc, Unavailable):
            limits.release_ai_reply(reservation)  # no model call was made
        repo.add_message(ticket_id, "system", "System",
                         f"{exc} Your message was saved. You can try again or request a technician.")
        repo.add_event(ticket_id, "ai_error", str(exc))
        return str(exc)

    repo.record_tokens(usage_id, result["tokens"]["input"], result["tokens"]["output"])
    with state_lock(ticket_id), connect() as conn:
        _apply(ticket_id, result, live, conn)
    return None


# ------------------------------------------------------------------ context

def _build_context(ticket: dict, history: list[dict], steps: list[dict], latest: str) -> str:
    """Compact ticket state plus recent transcript (keeps token use low)."""
    def listed(items):
        return "; ".join(items) if items else "unknown"

    return "\n".join([
        f"TICKET {ticket['code']} | category: {ticket['category']} | priority: {ticket['priority']}",
        f"Requester: {ticket['requester_name']} ({ticket['requester_department']})",
        f"Original description: {ticket['original_description']}",
        f"Operating system: {ticket['operating_system'] or 'unknown'}",
        f"Device: {ticket['device_info'] or 'unknown'}",
        f"Known symptoms: {listed(ticket['symptoms'])}",
        f"Error messages: {listed(ticket['error_messages'])}",
        f"Current diagnostic summary: {ticket['diagnostic_summary'] or 'none yet'}",
        "",
        "TROUBLESHOOTING STEPS SO FAR:",
        *([f"- [step_id={s['id']}] {s['description']} | outcome: {s['outcome']} | "
           f"result: {s['requester_result'] or 'no result reported yet'}" for s in steps] or ["- none"]),
        "",
        "RECENT CONVERSATION:",
        *[f"{m['sender_type'].upper()} ({m['sender_name']}): {m['content']}"
          for m in history[-config.HISTORY_MESSAGES:]],
        "",
        "LATEST REQUESTER MESSAGE:",
        latest,
    ])


# ------------------------------------------------------------------ planning (no writes)

@dataclass
class _Plan:
    """Everything an AI result changes, collected before a single write."""
    changes: dict = field(default_factory=dict)
    events: list = field(default_factory=list)
    step_updates: list = field(default_factory=list)
    new_steps: list = field(default_factory=list)

    def warn(self, ticket: dict, reason: str | None) -> None:
        if reason and not ticket["early_warning"] and not self.changes.get("early_warning"):
            self.changes.update(early_warning=1, early_warning_reason=reason, early_warning_at=now())
            self.events.append(("early_warning", f"Early warning raised: {reason}", None, None))


def _plan_triage(ticket: dict, triage: TriageResult, plan: _Plan, playbook=None) -> None:
    priority = rules.higher_priority(rules.triage_priority(triage), ticket["priority"])  # never lower
    if playbook and playbook.min_priority:  # incident playbooks set a minimum priority
        priority = rules.higher_priority(priority, playbook.min_priority)
    plan.changes.update(category=triage.category, priority=priority, summary=triage.summary.strip()[:90],
                        missing_information=triage.missing_information[:10],
                        routing_explanation=triage.routing_explanation[:500])
    impact = [text for flag, text in ((triage.blocks_essential_work, "Requester cannot do essential work"),
                                      (triage.affects_multiple_users, "Multiple people affected")) if flag]
    if impact and not ticket["details_locked"]:
        plan.changes["business_impact"] = "; ".join(impact)
    note = f" Playbook: {playbook.id.replace('_', ' ')}." if playbook else ""
    plan.events.append(("triaged", f"Triaged as {triage.category}, {priority}.{note}", ticket["priority"], priority))
    plan.warn(ticket, rules.early_warning_reason(
        priority, triage.category, security_incident=triage.security_incident,
        affects_multiple_users=triage.affects_multiple_users, blocks_essential_work=triage.blocks_essential_work))


def _plan_specialist(ticket: dict, agent: str, spec: SpecialistResult, result: dict, plan: _Plan) -> None:
    if agent != ticket["assigned_agent"]:
        previous = ticket["assigned_agent"] or (result.get("rerouted_from") or [None])[-1]
        plan.changes.update(assigned_agent=agent, category=agent)
        if previous:
            plan.changes["reroute_count"] = ticket["reroute_count"] + 1
            plan.events.append(("rerouted", f"Rerouted to the {rules.AGENT_LABELS[agent]}.", previous, agent))
        else:
            plan.events.append(("agent_assigned", f"Assigned to the {rules.AGENT_LABELS[agent]}.", None, agent))

    plan.changes.update(
        diagnostic_summary=spec.diagnostic_summary[:1500],
        potential_causes=spec.potential_causes[:8],
        recommended_next_steps=spec.recommended_next_steps[:8],
        sources=_merge_sources(ticket["sources"], result.get("sources") or []),
        **details.merged_changes(ticket, operating_system=spec.operating_system, device_info=spec.device_info,
                                 error_messages=spec.error_messages, symptoms=spec.symptoms),
    )

    # The AI may raise priority as it learns more, never lower it (technicians can).
    current = plan.changes.get("priority", ticket["priority"])
    raised = rules.higher_priority(current, spec.suggested_priority)
    if raised != current:
        plan.changes["priority"] = raised
        plan.events.append(("priority_changed", f"Priority raised to {raised} by AI assessment.", current, raised))
        plan.warn(ticket, rules.early_warning_reason(raised, agent, security_incident=agent == "security"))

    plan.step_updates = [(u.step_id, u.requester_result[:500], u.outcome) for u in spec.step_updates]
    plan.new_steps = [s[:300] for s in spec.new_steps[:3]]


# ------------------------------------------------------------------ applying (one transaction)

def _apply(ticket_id: int, result: dict, live: bool, conn) -> None:
    ticket = require_ticket(ticket_id, conn=conn)
    if ticket["status"] not in AI_ACTIVE or ticket["technician_id"]:
        reason = ("a technician took over" if ticket["technician_id"] or ticket["status"] == "In Progress"
                  else f"the ticket is now {ticket['status']}")
        repo.add_event(ticket_id, "ai_reply_discarded", f"AI reply discarded because {reason}.", conn=conn)
        return

    triage: TriageResult | None = result.get("triage")
    spec: SpecialistResult | None = result.get("result")
    judged = spec or triage  # whichever agent answered last judged the latest message
    plan = _Plan()
    playbook = playbooks.get(result.get("playbook"))
    if triage:
        _plan_triage(ticket, triage, plan, playbook)
    if ticket["status"] == "Open":
        plan.changes["status"] = "AI Troubleshooting"
        plan.events.append(("status_changed", "AI troubleshooting started.", "Open", "AI Troubleshooting"))
    if spec:
        _plan_specialist(ticket, result["agent"], spec, result, plan)

    repo.update_ticket(ticket_id, plan.changes, plan.events, conn=conn)
    for step_id, reported, outcome in plan.step_updates:
        repo.update_step(ticket_id, step_id, reported, outcome, conn=conn)  # ignores other tickets' steps
    if plan.new_steps:
        repo.add_steps(ticket_id, result["agent"], plan.new_steps, conn=conn)

    # "It works now" on an ongoing conversation: thank them and start the auto-close countdown.
    if judged.requester_confirmed_fixed and ticket["status"] != "Open":
        lifecycle.confirm_resolution(ticket_id, conn=conn)
        return

    sender = rules.AGENT_LABELS[result["agent"]] if spec else rules.AGENT_LABELS["triage"]
    reply = spec.reply if spec else result["clarifying_question"]
    repo.add_message(ticket_id, "ai", sender, reply, sources=result.get("sources") or [],
                     suggested_replies=_clean_suggestions(judged.suggested_replies), simulated=not live, conn=conn)
    _escalate_if_required(ticket_id, plan.changes.get("priority", ticket["priority"]), spec, conn, playbook)


def _escalate_if_required(ticket_id: int, priority: str, spec: SpecialistResult | None, conn, playbook=None) -> None:
    """Escalation is decided by backend rules, using the AI's recommendation as one input."""
    if rules.requires_immediate_escalation(priority):
        reason = f"Critical ({priority}) issue: immediate technician response required."
    elif playbook and playbook.escalate:
        reason = f"Matches the {playbook.id.replace('_', ' ')} playbook: a technician is needed."
    elif spec and spec.escalation_recommended:
        reason = spec.escalation_reason[:300] or "The AI recommended human assistance."
    else:
        failed = sum(1 for s in repo.get_steps(ticket_id, conn=conn) if s["outcome"] == "not_resolved")
        if failed < rules.FAILED_STEPS_BEFORE_ESCALATION:
            return
        reason = f"{failed} troubleshooting steps did not fix the issue."
    lifecycle.escalate(ticket_id, reason, conn=conn)


# ------------------------------------------------------------------ helpers

def _clean_suggestions(suggestions: list[str]) -> list[str]:
    """At most 3 short, distinct quick replies. Asking for a technician is always offered separately."""
    cleaned, seen = [], set()
    for text in suggestions:
        text = " ".join(text.split())[:60]
        if text and text.lower() not in seen and not rules.wants_human(text):
            seen.add(text.lower())
            cleaned.append(text)
    return cleaned[:3]


def _merge_sources(old: list[dict], new: list[dict]) -> list[dict]:
    urls = {s["url"] for s in old}
    return (old + [s for s in new if s["url"] not in urls])[-10:]
