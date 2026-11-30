"""The multi-agent workflow, built with LangGraph.

One run handles one requester message:

    START -> needs triage? -> Triage -> category clear? -> Specialist -> reroute? -> END
                                            (unclear) -> clarifying question -> END

The workflow only *returns* results. app/services/ai_turn.py validates them with
app/rules.py before anything is written to the database.

config.ASSISTANT_VERSION picks the agents' instructions: version 2 (default) adds the style guide,
example replies, incident playbooks, and knowledge-base lookups; version 1 is the original.
"""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app import config, rules
from app.ai import client, knowledge, mock, playbooks, prompts
from app.ai.schemas import SpecialistResult, SpecialistResultV2, TriageResult, TriageResultV2

MAX_REROUTES = 1  # per message: prevents agents bouncing a ticket back and forth


class WorkflowState(TypedDict, total=False):
    # Inputs, prepared by the service layer
    context: str            # compact ticket facts + recent transcript
    latest_message: str
    steps: list[dict]
    needs_triage: bool
    live: bool              # False = mock mode
    critical: bool          # ticket is (or becomes) P1
    agent: str
    version: int            # assistant version, fixed for the whole run
    summary: str            # the ticket's title so far (used to look up knowledge on follow-ups)
    # Outputs
    triage: TriageResult | None
    clarifying_question: str
    result: SpecialistResult | None
    reroutes: int
    rerouted_from: list[str]
    sources: list[dict]
    tokens: dict
    playbook: str           # version 2: the incident playbook triage picked ("none" if any)
    knowledge: list[str]    # version 2: titles of the knowledge-base entries given to the specialist


def _with_tokens(state: WorkflowState, used: dict) -> dict:
    total = state.get("tokens") or {"input": 0, "output": 0}
    return {"input": total["input"] + used["input"], "output": total["output"] + used["output"]}


def _version(state: WorkflowState) -> int:
    return state.get("version") or config.ASSISTANT_VERSION


def triage_node(state: WorkflowState) -> dict:
    v2 = _version(state) == 2
    if state["live"]:
        instructions, schema = (prompts.triage_v2(playbooks.GUIDE), TriageResultV2) if v2 else (prompts.TRIAGE, TriageResult)
        result, _, used = client.call_model(instructions, state["context"], schema, allow_search=False)
        tokens = _with_tokens(state, used)
    else:
        result, tokens = mock.triage(state["latest_message"]), state.get("tokens")

    update: dict = {"triage": result, "tokens": tokens}
    playbook = playbooks.get(getattr(result, "playbook", "none")) if v2 else None
    priority = rules.triage_priority(result)
    if playbook:
        update["playbook"] = playbook.id
        priority = rules.higher_priority(priority, playbook.min_priority or priority)
    if rules.requires_immediate_escalation(priority):
        update["critical"] = True  # the specialist gives only safe first steps
    if result.category == "general" and playbook:
        update["agent"] = playbooks.DEFAULT_AGENT[playbook.id]  # a known incident: act now, don't ask first
    elif result.category == "general":
        update["clarifying_question"] = (result.clarifying_question
                                         or "Could you tell me a bit more about the problem and what you were doing?")
    else:
        update["agent"] = result.category
    return update


def specialist_node(state: WorkflowState) -> dict:
    agent = state["agent"]
    if not state["live"]:
        return {"result": mock.specialist(agent, state["latest_message"], state.get("steps") or [])}
    transferred_from = (state.get("rerouted_from") or [None])[-1]
    update: dict = {}
    if _version(state) == 2:
        playbook = playbooks.get(state.get("playbook"))
        triage = state.get("triage")
        summary = triage.summary if triage else state.get("summary", "")  # follow-ups: the ticket's title
        found = knowledge.search(" ".join(filter(None, [state["latest_message"], summary])))
        update["knowledge"] = [a.title for a in found]
        instructions = prompts.specialist_v2(
            agent, critical=bool(state.get("critical")), transferred_from=transferred_from,
            playbook_text=playbooks.instructions(playbook) if playbook else "",
            knowledge_text=knowledge.as_context(found), escalating=bool(playbook and playbook.escalate))
        schema = SpecialistResultV2
    else:
        playbook = None
        instructions = prompts.specialist(agent, critical=bool(state.get("critical")), transferred_from=transferred_from)
        schema = SpecialistResult
    # Web search only on the first specialist call, so one reply never exceeds MAX_WEB_SEARCHES.
    result, sources, used = client.call_model(instructions, state["context"], schema,
                                              allow_search=transferred_from is None)
    if playbook:  # the app guarantees every required safety point reaches the requester
        reply = playbooks.complete_reply(result.reply, playbook, getattr(result, "playbook_points_covered", []),
                                          getattr(result, "playbook_points_not_applicable", []))
        result = result.model_copy(update={"reply": reply})
    return {**update, "result": result, "sources": (state.get("sources") or []) + sources,
            "tokens": _with_tokens(state, used)}


def reroute_node(state: WorkflowState) -> dict:
    return {"rerouted_from": (state.get("rerouted_from") or []) + [state["agent"]],
            "agent": state["result"].reroute_to, "reroutes": state.get("reroutes", 0) + 1}


def _after_start(state: WorkflowState) -> str:
    return "triage" if state.get("needs_triage") else "specialist"


def _after_triage(state: WorkflowState) -> str:
    return END if state.get("clarifying_question") else "specialist"


def _after_specialist(state: WorkflowState) -> str:
    target = state["result"].reroute_to
    if target not in ("none", state["agent"]) and state.get("reroutes", 0) < MAX_REROUTES:
        return "reroute"
    return END


def _build():
    graph = StateGraph(WorkflowState)
    graph.add_node("triage", triage_node)
    graph.add_node("specialist", specialist_node)
    graph.add_node("reroute", reroute_node)
    graph.add_conditional_edges(START, _after_start, ["triage", "specialist"])
    graph.add_conditional_edges("triage", _after_triage, ["specialist", END])
    graph.add_conditional_edges("specialist", _after_specialist, ["reroute", END])
    graph.add_edge("reroute", "specialist")
    return graph.compile()


_GRAPH = _build()


def run(state: WorkflowState) -> WorkflowState:
    # recursion_limit is a hard backstop against runaway loops (the longest normal path is 4 steps).
    return _GRAPH.invoke(state, config={"recursion_limit": 10})
