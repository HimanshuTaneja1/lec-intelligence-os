"""
LEC Intelligence OS — DEGRADE Node
Returns best partial answer with explicit acknowledgement of failures.
Never returns empty. Always tells the user what to do manually.
"""
from __future__ import annotations

import time
from datetime import datetime

from loguru import logger

from agent import log_node_event
from agent.budget import CostLedger
from agent.state import AgentState, AgentStatus


async def degrader_node(state: AgentState, ledger: CostLedger) -> AgentState:
    start = time.monotonic()

    successful = [r for r in state.tool_results if r.status == "success"]
    failed = [r for r in state.tool_results if r.status != "success"]

    partial_info = "\n\n".join(
        f"[{r.tool_name}]: {(r.output or '')[:500]}"
        for r in successful
    ) if successful else "No information was successfully retrieved."

    failure_summary = "\n".join(
        f"- {r.tool_name}: {r.status} — {r.error or 'Unknown error'}"
        for r in failed
    ) if failed else "No tool failures."

    manual_steps = []
    failed_tools = {r.tool_name for r in failed}
    if "web_search" in failed_tools:
        manual_steps.append("Search manually at https://www.google.com or https://www.gov.uk")
    if "knowledge_base" in failed_tools:
        manual_steps.append("Check LEC's internal database directly")
    if "document_qa" in failed_tools:
        manual_steps.append("Review the relevant documents in data/documents/")
    if not manual_steps:
        manual_steps.append("Retry the query with more specific terms")
        manual_steps.append("Check API key configuration in .env")

    reason = {
        AgentStatus.BUDGET_EXCEEDED: f"Budget cap of ${state.budget_cap_usd} was reached",
        AgentStatus.DEGRADED: f"{len(failed)} tool(s) failed, insufficient information retrieved",
    }.get(state.status, "Maximum iterations reached without complete answer")

    state.final_answer = (
        f"## Partial Answer\n\n"
        f"{partial_info}\n\n"
        f"---\n"
        f"## What Could Not Be Resolved\n\n"
        f"**Reason:** {reason}\n\n"
        f"**Tool failures:**\n{failure_summary}\n\n"
        f"## What You Can Do Manually\n\n"
        + "\n".join(f"{i+1}. {step}" for i, step in enumerate(manual_steps))
    )
    state.status = AgentStatus.DEGRADED
    state.completed_at = datetime.utcnow()

    duration = (time.monotonic() - start) * 1000
    log_node_event("degrader", state.session_id, duration)
    logger.warning(
        f"[DEGRADE] session={state.session_id[:8]} "
        f"successful_tools={len(successful)} failed_tools={len(failed)}"
    )
    return state