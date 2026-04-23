"""
LEC Intelligence OS — REFLECT Node
Evaluates whether observations fully answer the original query.
Routes to SYNTHESISE (complete), PLAN (re-plan), or DEGRADE (max iterations).
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime

from loguru import logger
from openai import AsyncOpenAI

from agent import log_node_event
from agent.budget import CostLedger, CostEntry
from agent.state import AgentState, AgentStatus, ReflectionResult

_CLIENT = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))

_SYSTEM_PROMPT = """You evaluate whether collected tool results fully answer a query.
Return JSON only:
{
  "complete": true/false,
  "confidence": 0.0-1.0,
  "gaps": ["gap1", "gap2"],
  "reasoning": "brief explanation"
}

complete=true if: all key facts are present, no critical gaps, answer can be synthesised.
complete=false if: key information is missing, tool errors left gaps, more research needed."""


async def reflector_node(state: AgentState, ledger: CostLedger) -> AgentState:
    start = time.monotonic()
    model = os.environ.get("MODEL_FAST", "gpt-4o-mini")

    if state.status in (AgentStatus.DEGRADED, AgentStatus.BUDGET_EXCEEDED):
        logger.info(f"[REFLECT] Status={state.status} — routing to degrade")
        return state

    if state.iterations >= state.max_iterations:
        state.status = AgentStatus.DEGRADED
        logger.warning(f"[REFLECT] Max iterations ({state.max_iterations}) reached")
        return state

    user_content = (
        f"Original query: {state.query}\n\n"
        f"Tool results collected:\n{state.observations[:3000]}"
    )

    try:
        response = await _CLIENT.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            temperature=0,
            response_format={"type": "json_object"},
            max_tokens=300,
        )
        usage = response.usage
        cost = ledger.calculate_cost(model, usage.prompt_tokens, usage.completion_tokens)
        ledger.record(CostEntry(
            timestamp=datetime.utcnow(), node="reflector", operation="reflect",
            model=model, tokens_in=usage.prompt_tokens,
            tokens_out=usage.completion_tokens, cost_usd=cost,
        ))
        state.total_tokens += usage.prompt_tokens + usage.completion_tokens
        state.total_cost_usd += cost
        state.budget_remaining_usd = state.budget_cap_usd - state.total_cost_usd

        data = json.loads(response.choices[0].message.content)
        result = ReflectionResult(
            complete=data.get("complete", False),
            confidence=float(data.get("confidence", 0.0)),
            gaps=data.get("gaps", []),
            reasoning=data.get("reasoning", ""),
        )
        state.reflection_result = result
        state.confidence_score = result.confidence
        state.reflection = (
            f"Complete: {result.complete} | Confidence: {result.confidence:.2f}\n"
            f"Gaps: {result.gaps}\n"
            f"Reasoning: {result.reasoning}"
        )

        if result.complete or result.confidence >= 0.85:
            state.status = AgentStatus.SUCCESS
        elif state.iterations >= state.max_iterations:
            state.status = AgentStatus.DEGRADED

        duration = (time.monotonic() - start) * 1000
        log_node_event("reflector", state.session_id, duration,
                       usage.prompt_tokens, usage.completion_tokens, cost)
        logger.info(
            f"[REFLECT] session={state.session_id[:8]} "
            f"complete={result.complete} confidence={result.confidence:.2f} "
            f"gaps={len(result.gaps)} status={state.status}"
        )

    except Exception as e:
        logger.error(f"[REFLECT] Error: {e} — defaulting to synthesise")
        state.status = AgentStatus.SUCCESS

    return state