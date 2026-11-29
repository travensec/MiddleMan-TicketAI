"""The multi-agent workflow, built with LangGraph.

One run handles one requester message:

    START -> needs triage? -> Triage -> category clear? -> Specialist -> reroute? -> END
                                            (unclear) -> clarifying question -> END

The workflow only *returns* results. app/services/ai_turn.py validates them with
app/rules.py before anything is written to the database.
"""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app import rules
from app.ai import client, mock, prompts
from app.ai.schemas import SpecialistResult, TriageResult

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
    # Outputs
    triage: TriageResult | None
    clarifying_question: str
    result: SpecialistResult | None
    reroutes: int
    rerouted_from: list[str]
    sources: list[dict]
    tokens: dict


def _with_tokens(state: WorkflowState, used: dict) -> dict:
    total = state.get("tokens") or {"input": 0, "output": 0}
    return {"input": total["input"] + used["input"], "output": total["output"] + used["output"]}


def triage_node(state: WorkflowState) -> dict:
    if state["live"]:
        result, _, used = client.call_model(prompts.TRIAGE, state["context"], TriageResult, allow_search=False)
        tokens = _with_tokens(state, used)
    else:
        result, tokens = mock.triage(state["latest_message"]), state.get("tokens")

    update: dict = {"triage": result, "tokens": tokens}
    if rules.requires_immediate_escalation(rules.triage_priority(result)):
        update["critical"] = True  # the specialist gives only safe first steps
    if result.category == "general":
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
    instructions = prompts.specialist(agent, critical=bool(state.get("critical")), transferred_from=transferred_from)
    # Web search only on the first specialist call, so one reply never exceeds MAX_WEB_SEARCHES.
    result, sources, used = client.call_model(instructions, state["context"], SpecialistResult,
                                              allow_search=transferred_from is None)
    return {"result": result, "sources": (state.get("sources") or []) + sources,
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
