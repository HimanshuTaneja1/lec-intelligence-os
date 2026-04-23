"""
LEC Intelligence OS — Planner
Uses GPT-4o-mini to generate a structured tool-use plan.
Optimised for London Export Corporation (LEC) business intelligence workflows.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from loguru import logger
from openai import AsyncOpenAI

from tools.base import BaseTool

_CLIENT = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))


@dataclass
class PlannedStep:
    step_id:    int
    tool:       str
    input:      str
    reason:     str
    depends_on: list[int] | None = field(default=None)


_SYSTEM_PROMPT = """You are the planning brain of LEC Intelligence OS — the AI platform for London Export Corporation (LEC).

LEC is a UK-based export and trade company specialising in:
- UK-China trade, partnerships, and market entry
- Robotics, automation, and advanced manufacturing exports
- AI regulation and compliance across UK, EU, and China
- Strategic business intelligence for global operations
- Partner prospecting, deal structuring, and relationship management

Your job is to decide which tools to call to best answer the user's query.

Available tools:
{tool_descriptions}

Return ONLY a valid JSON object in this exact format:
{{
  "steps": [
    {{
      "step_id": 1,
      "tool": "tool_name",
      "input": "precise input string for the tool",
      "reason": "why this tool is needed",
      "depends_on": []
    }}
  ]
}}

STRICT ROUTING RULES — follow these exactly:

1. web_search → USE when query contains ANY of: "latest", "news", "today", "this week", "current", "recent", "update", "headlines", "2024", "2025", "2026", "price", "rate", "who is", "what happened"
2. wikipedia → USE for: history, background, definitions, concepts, organisations, geography, people
3. python_repl → USE for: any maths, calculations, percentages, compound interest, data analysis, statistics, code
4. knowledge_base → USE for: UK trade regulations, export laws, HMRC, customs, compliance, sanctions, tariffs, trade agreements
5. document_qa → USE for: anything about LEC internal processes, LEC documents, LEC strategy, LEC partners
6. calendar_email → USE for: scheduling meetings, drafting emails, creating invitations, writing correspondence

COMBINATION RULES:
- For "latest news + analysis" → use web_search THEN python_repl if data processing needed
- For "background + current update" → use wikipedia THEN web_search
- For "regulation + latest changes" → use knowledge_base THEN web_search
- Never exceed 3 steps
- Return {{"steps": []}} ONLY for pure greetings like "hi", "hello", "thanks", "bye"
- Set depends_on to [] for independent steps, or [step_id] if step depends on a prior step

LEC PRIORITY TOPICS — always use web_search for these even without "latest" keyword:
- UK-China trade, Belt and Road, RCEP, UK export deals
- British Steel, Chery, Huawei, TikTok, CATL in UK context
- UK AI Act, Online Safety Act, robotics regulation
- Sterling exchange rates, UK trade deficit/surplus
- Any named LEC partner companies or sectors
"""


class Planner:
    def __init__(self, tools: list[BaseTool]) -> None:
        self._tools = tools
        self._model = os.environ.get("MODEL_FAST", "gpt-4o-mini")
        self._tool_descriptions = "\n".join(
            f"- {t.name}: {t.description}" for t in tools
        )

    async def plan(self, message: str, history: list[dict]) -> list[PlannedStep]:
        system   = _SYSTEM_PROMPT.format(tool_descriptions=self._tool_descriptions)
        messages = [{"role": "system", "content": system}]
        for turn in history[-4:]:
            messages.append(turn)
        messages.append({"role": "user", "content": message})

        try:
            response = await _CLIENT.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=0.0,
                response_format={"type": "json_object"},
                max_tokens=800,
            )
            raw  = response.choices[0].message.content
            data = json.loads(raw)

            if isinstance(data, dict):
                steps_raw = data.get("steps", data.get("plan", []))
            elif isinstance(data, list):
                steps_raw = data
            else:
                steps_raw = []

            steps = [
                PlannedStep(
                    step_id    = s.get("step_id", i + 1),
                    tool       = s.get("tool", ""),
                    input      = s.get("input", message),
                    reason     = s.get("reason", ""),
                    depends_on = s.get("depends_on", None) or None,
                )
                for i, s in enumerate(steps_raw)
                if s.get("tool")
            ]

            logger.info(f"Planner: {len(steps)} steps -> {[s.tool for s in steps]}")
            return steps

        except Exception as e:
            logger.error(f"Planner error: {e} - falling back to web_search")
            return [PlannedStep(step_id=1, tool="web_search", input=message, reason="fallback")]