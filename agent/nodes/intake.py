"""
LEC Intelligence OS — INTAKE Node
Classifies query type, extracts entities.
Uses gpt-4o-mini (cheap, fast).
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
from agent.state import AgentState, QueryClassification

_CLIENT = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))

_SYSTEM_PROMPT = """You are the intake classifier for LEC Intelligence OS.
LEC (London Export Corporation) operates four divisions:
- LEC Beverages (Tsingtao distribution)
- LEC Robotics (Chinese robotics UK/Europe distribution)
- LEC Industries (AI solutions)
- LEC Global Capital (fund management, UK-China investments)

Classify the query and extract entities. Return JSON only:
{
  "classification": "factual|analytical|computational|compositional",
  "entities": ["entity1", "entity2"],
  "reasoning": "brief explanation"
}

Classifications:
- factual: single-fact lookup (price, definition, current status)
- analytical: requires comparison, analysis, or synthesis across sources
- computational: requires calculation, formula, or code execution
- compositional: requires multiple tools, multi-step reasoning, combines above types
"""


async def intake_node(state: AgentState, ledger: CostLedger) -> AgentState:
    start = time.monotonic()
    model = os.environ.get("MODEL_FAST", "gpt-4o-mini")

    try:
        response = await _CLIENT.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": state.query},
            ],
            temperature=0,
            response_format={"type": "json_object"},
            max_tokens=200,
        )
        usage = response.usage
        cost = ledger.calculate_cost(model, usage.prompt_tokens, usage.completion_tokens)
        ledger.record(CostEntry(
            timestamp=datetime.utcnow(), node="intake", operation="classify",
            model=model, tokens_in=usage.prompt_tokens,
            tokens_out=usage.completion_tokens, cost_usd=cost,
        ))

        data = json.loads(response.choices[0].message.content)
        classification_str = data.get("classification", "factual").upper()
        try:
            state.query_classification = QueryClassification(classification_str.lower())
        except ValueError:
            state.query_classification = QueryClassification.FACTUAL

        state.extracted_entities = data.get("entities", [])
        state.total_tokens += usage.prompt_tokens + usage.completion_tokens
        state.total_cost_usd += cost
        state.budget_remaining_usd = state.budget_cap_usd - state.total_cost_usd

        duration = (time.monotonic() - start) * 1000
        log_node_event("intake", state.session_id, duration,
                       usage.prompt_tokens, usage.completion_tokens, cost)
        logger.info(
            f"[INTAKE] session={state.session_id[:8]} "
            f"classification={state.query_classification} "
            f"entities={state.extracted_entities}"
        )

    except Exception as e:
        logger.error(f"[INTAKE] Error: {e}")
        state.query_classification = QueryClassification.FACTUAL
        state.extracted_entities = []

    return state