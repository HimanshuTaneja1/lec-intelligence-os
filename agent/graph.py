"""
LEC Intelligence OS — LangGraph StateGraph
Wires all 7 nodes into a deterministic state machine.

Graph flow:
START → INTAKE → PLAN → EXECUTE → OBSERVE → REFLECT
                                              ├─ SUCCESS → SYNTHESISE → END
                                              ├─ RUNNING (gaps) → PLAN (re-plan)
                                              ├─ DEGRADED → DEGRADE → END
                                              └─ BUDGET_EXCEEDED → DEGRADE → END
"""
from __future__ import annotations

from langgraph.graph import StateGraph, END

from agent.budget import CostLedger
from agent.state import AgentState, AgentStatus
from agent.nodes.intake import intake_node
from agent.nodes.planner import planner_node
from agent.nodes.executor import executor_node
from agent.nodes.observer import observer_node
from agent.nodes.reflector import reflector_node
from agent.nodes.synthesiser import synthesiser_node
from agent.nodes.degrader import degrader_node
from tools.base import BaseTool


def _route_after_reflect(state: AgentState) -> str:
    if state.status == AgentStatus.SUCCESS:
        return "synthesiser"
    if state.status in (AgentStatus.DEGRADED, AgentStatus.BUDGET_EXCEEDED, AgentStatus.FAILED):
        return "degrader"
    if state.iterations >= state.max_iterations:
        return "degrader"
    return "planner"


def _route_after_observe(state: AgentState) -> str:
    if state.status == AgentStatus.BUDGET_EXCEEDED:
        return "degrader"
    if state.status == AgentStatus.DEGRADED:
        return "degrader"
    return "reflector"


def build_graph(
    tools: dict[str, BaseTool],
    ledger: CostLedger,
) -> object:
    graph = StateGraph(AgentState)

    graph.add_node("intake",      lambda s: intake_node(s, ledger))
    graph.add_node("planner",     lambda s: planner_node(s, ledger))
    graph.add_node("executor",    lambda s: executor_node(s, tools, ledger))
    graph.add_node("observer",    lambda s: observer_node(s, ledger))
    graph.add_node("reflector",   lambda s: reflector_node(s, ledger))
    graph.add_node("synthesiser", lambda s: synthesiser_node(s, ledger))
    graph.add_node("degrader",    lambda s: degrader_node(s, ledger))

    graph.set_entry_point("intake")

    graph.add_edge("intake",   "planner")
    graph.add_edge("planner",  "executor")
    graph.add_edge("executor", "observer")

    graph.add_conditional_edges(
        "observer",
        _route_after_observe,
        {"reflector": "reflector", "degrader": "degrader"},
    )

    graph.add_conditional_edges(
        "reflector",
        _route_after_reflect,
        {"synthesiser": "synthesiser", "degrader": "degrader", "planner": "planner"},
    )

    graph.add_edge("synthesiser", END)
    graph.add_edge("degrader",    END)

    return graph.compile()


def create_agent(
    budget_cap_usd: float = 0.50,
    max_iterations: int = 5,
    model_planner: str = "gpt-4o",
    model_fast: str = "gpt-4o-mini",
    prompt_version: str = "B",
) -> tuple[object, CostLedger]:
    import os
    os.environ.setdefault("MODEL_PLANNER", model_planner)
    os.environ.setdefault("MODEL_FAST", model_fast)

    from tools import get_all_tools
    tools = get_all_tools()
    ledger = CostLedger(budget_cap_usd=budget_cap_usd)
    compiled = build_graph(tools, ledger)
    return compiled, ledger