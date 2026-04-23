"""
LEC Intelligence OS — SYNTHESISE Node
Constructs final answer with tool citations, confidence score, cost summary.
Uses gpt-4o — this is the customer-facing output, quality matters.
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

_SYSTEM_PROMPT = """You are the synthesis engine for LEC Intelligence OS.
Construct a comprehensive, accurate final answer from the tool results provided.

Requirements:
1. Answer the original query completely and directly
2. Cite which tool provided each key piece of information: [Source: tool_name]
3. If information came from LEC's internal database, note it as [Source: LEC Knowledge Base]
4. Acknowledge any gaps or uncertainties explicitly
5. Be concise but complete — no padding, no repetition
6. For numerical results, show the calculation clearly
7. For regulatory information, be precise and cite the regulation name"""


async def synthesiser_node(state: AgentState, ledger: CostLedger) -> AgentState:
    start = time.monotonic()
    model = os.environ.get("MODEL_PLANNER", "gpt-4o")

    context = (
        f"Original query: {state.query}\n\n"
        f"Classification: {state.query_classification}\n\n"
        f"Tool results:\n{state.observations[:4000]}\n\n"
        f"Reflection: {state.reflection}"
    )

    try:
        response = await _CLIENT.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": context},
            ],
            temperature=0.2,
            max_tokens=1500,
        )
        usage = response.usage
        cost = ledger.calculate_cost(model, usage.prompt_tokens, usage.completion_tokens)
        ledger.record(CostEntry(
            timestamp=datetime.utcnow(), node="synthesiser", operation="synthesise",
            model=model, tokens_in=usage.prompt_tokens,
            tokens_out=usage.completion_tokens, cost_usd=cost,
        ))
        state.total_tokens += usage.prompt_tokens + usage.completion_tokens
        state.total_cost_usd += cost
        state.budget_remaining_usd = state.budget_cap_usd - state.total_cost_usd

        answer = response.choices[0].message.content.strip()
        breakdown = ledger.get_breakdown()
        cost_summary = (
            f"\n\n---\n*Cost: ${breakdown['total_usd']:.4f} | "
            f"Tokens: {state.total_tokens:,} | "
            f"Confidence: {state.confidence_score:.2f}*"
        )
        state.final_answer = answer + cost_summary
        state.status = AgentStatus.SUCCESS
        state.completed_at = datetime.utcnow()

        duration = (time.monotonic() - start) * 1000
        log_node_event("synthesiser", state.session_id, duration,
                       usage.prompt_tokens, usage.completion_tokens, cost)
        logger.info(
            f"[SYNTHESISE] session={state.session_id[:8]} "
            f"answer_len={len(answer)} cost=${breakdown['total_usd']:.4f}"
        )

    except Exception as e:
        logger.error(f"[SYNTHESISE] Error: {e}")
        state.final_answer = f"Synthesis failed: {e}. Raw observations:\n{state.observations[:1000]}"
        state.status = AgentStatus.FAILED

    return state