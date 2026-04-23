"""
LEC Intelligence OS — PLAN Node
Generates structured JSON execution plan with dependency graph.
Uses gpt-4o (planning quality determines everything downstream).
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime
from graphlib import TopologicalSorter, CycleError

from loguru import logger
from openai import AsyncOpenAI

from agent import log_node_event
from agent.budget import CostLedger, CostEntry
from agent.state import AgentState, PlanStep

_CLIENT = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))

_PROMPT_VERSION_B = """You are the strategic planner for LEC Intelligence OS.

Available tools:
- web_search(query): Search web for current information, news, prices, regulations
- calculator(code): Execute Python for maths, compound interest, percentages, statistics
- knowledge_base(query): Query LEC's database of companies, regulations, AI models, divisions
- document_qa(query): Search LEC's internal docs on AI research, UK regulations, robotics compliance
- calendar_email(task): Generate calendar events (iCal) and professional email drafts
- wikipedia(query): Look up factual encyclopaedic information

Your task: Produce a step-by-step execution plan as JSON.

Rules:
1. Use ONLY tools needed — do not add unnecessary steps
2. Mark can_parallel=true for steps with no dependencies
3. depends_on lists step_ids that must complete first
4. Be specific in input_params — the executor uses them directly
5. Prefer parallel execution where possible

Return JSON only:
{
  "reasoning": "why these tools in this order",
  "steps": [
    {
      "step_id": 1,
      "description": "what this step does",
      "tool": "tool_name",
      "input_params": {"param": "value"},
      "depends_on": [],
      "can_parallel": true,
      "estimated_tokens": 500
    }
  ]
}"""

_PROMPT_VERSION_A = "You are a helpful AI assistant. Answer the user's query using the tools available to you."


async def planner_node(state: AgentState, ledger: CostLedger) -> AgentState:
    start = time.monotonic()
    model = os.environ.get("MODEL_PLANNER", "gpt-4o")

    system_prompt = _PROMPT_VERSION_B if state.prompt_version == "B" else _PROMPT_VERSION_A

    context = f"Query: {state.query}"
    if state.observations:
        context += f"\n\nPrevious observations (iteration {state.iterations}):\n{state.observations}"
    if state.reflection:
        context += f"\n\nReflection gaps to address:\n{state.reflection}"

    try:
        response = await _CLIENT.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": context},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
            max_tokens=1000,
        )
        usage = response.usage
        cost = ledger.calculate_cost(model, usage.prompt_tokens, usage.completion_tokens)
        ledger.record(CostEntry(
            timestamp=datetime.utcnow(), node="planner", operation="plan",
            model=model, tokens_in=usage.prompt_tokens,
            tokens_out=usage.completion_tokens, cost_usd=cost,
        ))
        state.total_tokens += usage.prompt_tokens + usage.completion_tokens
        state.total_cost_usd += cost
        state.budget_remaining_usd = state.budget_cap_usd - state.total_cost_usd

        data = json.loads(response.choices[0].message.content)
        raw_steps = data.get("steps", [])

        steps = []
        dep_graph: dict[int, set[int]] = {}
        for s in raw_steps:
            step = PlanStep(**s)
            step.depends_on = [d for d in step.depends_on if d != step.step_id]
            dep_graph[step.step_id] = set(step.depends_on)
            steps.append(step)

        try:
            ts = TopologicalSorter(dep_graph)
            ts.prepare()
        except CycleError as e:
            logger.warning(f"[PLANNER] Circular dependency detected, flattening: {e}")
            for step in steps:
                step.depends_on = []
                step.can_parallel = True

        state.plan = steps
        state.iterations += 1

        duration = (time.monotonic() - start) * 1000
        log_node_event("planner", state.session_id, duration,
                       usage.prompt_tokens, usage.completion_tokens, cost)
        logger.info(
            f"[PLAN] session={state.session_id[:8]} "
            f"steps={len(steps)} iteration={state.iterations}"
        )

    except Exception as e:
        logger.error(f"[PLANNER] Error: {e}")

    return state