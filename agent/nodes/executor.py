"""
LEC Intelligence OS — EXECUTE Node
Executes tool plan respecting dependency DAG.
Parallel branches via asyncio.gather(), sequential via ordered execution.
Loop detection via call_fingerprints. Tool result cache prevents redundant calls.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
from datetime import datetime
from graphlib import TopologicalSorter

from loguru import logger

from agent import log_node_event
from agent.budget import CostLedger, BudgetExceededError
from agent.state import AgentState, PlanStep, ToolResult, AgentStatus
from tools.base import BaseTool


def _fingerprint(tool_name: str, params: dict) -> str:
    raw = tool_name + json.dumps(params, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


async def _run_single_tool(
    step: PlanStep,
    tools: dict[str, BaseTool],
    state: AgentState,
    ledger: CostLedger,
) -> ToolResult:
    if not ledger.check_budget():
        return ToolResult(
            tool_name=step.tool, step_id=step.step_id,
            status="budget_exceeded",
            error=f"Budget cap ${ledger.budget_cap_usd} reached",
            latency_ms=0.0, timestamp=datetime.utcnow(),
        )

    fp = _fingerprint(step.tool, step.input_params)
    if fp in state.call_fingerprints:
        logger.warning(f"[EXECUTOR] Loop detected: {step.tool} — skipping")
        return ToolResult(
            tool_name=step.tool, step_id=step.step_id,
            status="error",
            error="Loop detected: identical tool+params already executed",
            latency_ms=0.0, timestamp=datetime.utcnow(),
        )

    cache_key = fp
    if cache_key in state.tool_result_cache:
        logger.info(f"[EXECUTOR] Cache hit: {step.tool} step={step.step_id}")
        return ToolResult(
            tool_name=step.tool, step_id=step.step_id,
            status="success",
            output=f"[Cached] {state.tool_result_cache[cache_key]}",
            latency_ms=0.0, timestamp=datetime.utcnow(),
        )

    state.call_fingerprints.add(fp)

    tool = tools.get(step.tool)
    if not tool:
        return ToolResult(
            tool_name=step.tool, step_id=step.step_id,
            status="error",
            error=f"Unknown tool: {step.tool}. Available: {list(tools.keys())}",
            latency_ms=0.0, timestamp=datetime.utcnow(),
        )

    try:
        result = await asyncio.wait_for(
            tool.run(**step.input_params, step_id=step.step_id),
            timeout=10.0,
        )
        if result.status == "success" and result.output:
            state.tool_result_cache[cache_key] = result.output[:2000]
        return result
    except asyncio.TimeoutError:
        return ToolResult(
            tool_name=step.tool, step_id=step.step_id,
            status="timeout",
            error=f"Tool {step.tool} exceeded 10s timeout",
            latency_ms=10000.0, timestamp=datetime.utcnow(),
        )
    except Exception as e:
        return ToolResult(
            tool_name=step.tool, step_id=step.step_id,
            status="error", error=f"{type(e).__name__}: {e}",
            latency_ms=0.0, timestamp=datetime.utcnow(),
        )


async def executor_node(
    state: AgentState,
    tools: dict[str, BaseTool],
    ledger: CostLedger,
) -> AgentState:
    start = time.monotonic()

    if not state.plan:
        logger.warning("[EXECUTOR] Empty plan — skipping execution")
        return state

    dep_graph: dict[int, set[int]] = {
        step.step_id: set(step.depends_on) for step in state.plan
    }
    step_map: dict[int, PlanStep] = {step.step_id: step for step in state.plan}

    sorter = TopologicalSorter(dep_graph)
    sorter.prepare()

    new_results: list[ToolResult] = []

    while sorter.is_active():
        ready_ids = list(sorter.get_ready())
        if not ready_ids:
            break

        ready_steps = [step_map[sid] for sid in ready_ids if sid in step_map]
        parallel = [s for s in ready_steps if s.can_parallel]
        sequential = [s for s in ready_steps if not s.can_parallel]

        if parallel:
            tasks = [_run_single_tool(s, tools, state, ledger) for s in parallel]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for step, result in zip(parallel, results):
                if isinstance(result, ToolResult):
                    new_results.append(result)
                sorter.done(step.step_id)

        for step in sequential:
            result = await _run_single_tool(step, tools, state, ledger)
            new_results.append(result)
            sorter.done(step.step_id)

    state.tool_results.extend(new_results)

    duration = (time.monotonic() - start) * 1000
    log_node_event("executor", state.session_id, duration)
    logger.info(
        f"[EXECUTE] session={state.session_id[:8]} "
        f"tools_run={len(new_results)} "
        f"success={sum(1 for r in new_results if r.status == 'success')}"
    )
    return state