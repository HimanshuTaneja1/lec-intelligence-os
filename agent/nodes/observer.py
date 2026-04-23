"""
LEC Intelligence OS — OBSERVE Node
Collects ToolResults, trims context, checks budget, detects cascade failures.
"""
from __future__ import annotations

import os
import time
from datetime import datetime

from loguru import logger
from openai import AsyncOpenAI

from agent import log_node_event
from agent.budget import CostLedger, CostEntry
from agent.state import AgentState, AgentStatus

_CLIENT = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))
_MAX_OUTPUT_TOKENS = 800


def _trim_output(output: str, max_tokens: int = _MAX_OUTPUT_TOKENS) -> str:
    max_chars = max_tokens * 4
    if len(output) <= max_chars:
        return output
    return output[:max_chars] + f"\n... [trimmed {len(output) - max_chars} chars]"


async def observer_node(state: AgentState, ledger: CostLedger) -> AgentState:
    start = time.monotonic()

    if not ledger.check_budget():
        state.status = AgentStatus.BUDGET_EXCEEDED
        logger.warning(f"[OBSERVE] Budget exceeded: ${ledger.total_cost_usd:.4f} > ${ledger.budget_cap_usd:.4f}")
        return state

    all_results = state.tool_results
    failed_count = sum(1 for r in all_results if r.status != "success")

    if failed_count >= 2:
        state.status = AgentStatus.DEGRADED
        logger.warning(f"[OBSERVE] {failed_count} tool failures — triggering degradation")

    obs_parts = []
    for result in all_results[-10:]:
        if result.status == "success" and result.output:
            trimmed = _trim_output(result.output)
            obs_parts.append(
                f"[Tool: {result.tool_name} | Step: {result.step_id} | "
                f"Latency: {result.latency_ms:.0f}ms]\n{trimmed}"
            )
        elif result.status != "success":
            obs_parts.append(
                f"[Tool: {result.tool_name} | Step: {result.step_id} | "
                f"Status: {result.status}]\nError: {result.error}"
            )

    state.observations = "\n\n---\n\n".join(obs_parts)

    state.total_cost_usd = ledger.total_cost_usd
    state.budget_remaining_usd = state.budget_cap_usd - state.total_cost_usd

    duration = (time.monotonic() - start) * 1000
    log_node_event("observer", state.session_id, duration)
    logger.info(
        f"[OBSERVE] session={state.session_id[:8]} "
        f"results={len(all_results)} failed={failed_count} "
        f"obs_len={len(state.observations)}"
    )
    return state