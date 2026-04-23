"""
LEC Intelligence OS — AgentRunner v2
ReAct loop: parallel execution, cost tracking, retry/fallback, loop prevention.
"""
from __future__ import annotations

import asyncio
import os
import re
import time
import uuid
from typing import AsyncIterator

from loguru import logger
from openai import AsyncOpenAI

from agent.memory import ConversationMemory
from agent.planner import Planner, PlannedStep
from agent.state import AgentState, StepRecord, ToolResult
from agent.cost_tracker import CostTracker, BudgetExceededError
from tools.web_search import WebSearchTool
from tools.python_repl import PythonREPLTool as PythonReplTool
from tools.knowledge_base import KnowledgeBaseTool
from tools.document_qa import DocumentQATool
from tools.calendar_email import CalendarEmailTool
from tools.wikipedia import WikipediaLookupTool

_ALL_TOOLS = [
    WebSearchTool(),
    PythonReplTool(),
    KnowledgeBaseTool(),
    DocumentQATool(),
    CalendarEmailTool(),
    WikipediaLookupTool(),
]
_TOOL_MAP  = {t.name: t for t in _ALL_TOOLS}
_MAX_RETRY = 2
_FALLBACK  = {"web_search": "wikipedia", "knowledge_base": "web_search"}

_NEWS_KEYWORDS = [
    "latest", "news", "headlines", "today", "current", "recent",
    "update", "2026", "2025", "uk-china", "trade deal", "tariff",
]
_CALC_KEYWORDS = [
    "calculate", "compound", "interest", "percent", "percentage",
    "how much", "total", "sum", "multiply", "divide", "growth",
]


def _offline_fallback_assignments(missing_vars: list[str]) -> dict[str, str]:
    """Last-resort numeric assumptions when live search yields no parseable rates."""
    out: dict[str, str] = {}
    if "exchange_rate" in missing_vars:
        v = os.environ.get("OFFLINE_FALLBACK_GBP_CNY", "9.2")
        out["exchange_rate"] = f"exchange_rate = float({v})  # offline fallback when search unavailable"
    if "base_rate" in missing_vars:
        pct = os.environ.get("OFFLINE_FALLBACK_BOE_BASE_RATE_PCT", "4.5")
        out["base_rate"] = f"base_rate = float({pct}) / 100  # offline fallback (annual % as decimal)"
    if "inflation_rate" in missing_vars:
        pct = os.environ.get("OFFLINE_FALLBACK_UK_INFLATION_PCT", "3.0")
        out["inflation_rate"] = f"inflation_rate = float({pct}) / 100  # offline fallback (annual % as decimal)"
    return out


def _assignments_from_tool_text(txt: str, vars_needed: list[str]) -> list[str]:
    assigns: list[str] = []
    for var in vars_needed:
        if var in ("base_rate", "inflation_rate"):
            pct = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*%", txt)
            if pct:
                assigns.append(f"{var} = {pct.group(1)} / 100")
                continue
        if var == "exchange_rate":
            dec = re.search(
                r"(?:GBP|gbp|\xA3)\s*(?:to|=|:)\s*(?:CNY|cny|yuan|RMB)\s*[:\s]*([0-9]+\.[0-9]+)",
                txt,
                re.I,
            )
            if dec:
                assigns.append(f"{var} = {dec.group(1)}")
                continue
            dec2 = re.search(r"([0-9]+\.[0-9]{2,})\s*(?:CNY|cny|yuan)", txt, re.I)
            if dec2:
                assigns.append(f"{var} = {dec2.group(1)}")
                continue
        num = re.search(r"([0-9]+(?:\.[0-9]+)?)", txt)
        if num:
            assigns.append(f"{var} = {num.group(1)}")
    return assigns


def _keyword_plan(message: str) -> list[PlannedStep] | None:
    msg   = message.lower()
    has_news = any(kw in msg for kw in _NEWS_KEYWORDS)
    has_calc = any(kw in msg for kw in _CALC_KEYWORDS)

    # Let the LLM planner handle calculation/compositional prompts so it can
    # choose valid python_repl inputs and dependencies instead of forcing raw NL.
    if has_calc:
        return None

    steps = []
    if has_news:
        steps.append(PlannedStep(
            step_id=1, tool="web_search", input=message,
            reason="news/current events", depends_on=None,
        ))
    return steps or None


async def _run_with_retry(tool, query: str, step_id: int) -> ToolResult:
    for attempt in range(1, _MAX_RETRY + 1):
        result: ToolResult = await tool.run(query, step_id=step_id)
        if result.status == "success":
            return result
        logger.warning(f"Tool {tool.name} attempt {attempt} failed: {result.error}")
        await asyncio.sleep(0.5 * attempt)

    fallback_name = _FALLBACK.get(tool.name)
    if fallback_name and (fb_tool := _TOOL_MAP.get(fallback_name)):
        logger.info(f"Falling back {tool.name} -> {fallback_name}")
        fb_result = await fb_tool.run(query, step_id=step_id)
        fb_result.metadata = fb_result.metadata or {}
        fb_result.metadata["fallback_from"] = tool.name
        return fb_result

    return result


def _prepare_python_input(step: PlannedStep, state: AgentState) -> str:
    code = step.input
    missing_vars = []
    for var in ("exchange_rate", "base_rate", "inflation_rate"):
        if var in code and f"{var} =" not in code:
            missing_vars.append(var)
    if not missing_vars:
        return code

    dep_ids = set(getattr(step, "depends_on", None) or [])
    candidates = list(state.tool_results)
    if dep_ids:
        candidates = [r for r in candidates if r.step_id in dep_ids]

    still = list(missing_vars)
    all_assigns: list[str] = []

    for rec in reversed(candidates):
        if rec.result.status != "success" or not rec.result.output:
            continue
        if rec.tool not in ("web_search", "wikipedia", "knowledge_base"):
            continue
        txt = rec.result.output
        got = _assignments_from_tool_text(txt, still)
        if not got:
            continue
        all_assigns.extend(got)
        for line in got:
            var = line.split("=")[0].strip()
            if var in still:
                still.remove(var)
        if not still:
            break

    if still:
        fb = _offline_fallback_assignments(still)
        for var in still:
            if var in fb:
                all_assigns.append(fb[var])

    if not all_assigns:
        return code
    return "\n".join(all_assigns) + "\n" + code


class AgentRunner:
    def __init__(self) -> None:
        self._client    = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))
        self._memory    = ConversationMemory()
        self._planner   = Planner(tools=_ALL_TOOLS)
        self._model     = os.environ.get("MODEL_MAIN", "gpt-4o")
        self._max_steps = int(os.environ.get("MAX_STEPS", "6"))
        self._timeout_s = float(os.environ.get("AGENT_TIMEOUT_S", "30"))

    async def _make_plan(self, message: str, history: list[dict]) -> list[PlannedStep]:
        forced = _keyword_plan(message)
        if forced:
            logger.info(f"Keyword plan: {[s.tool for s in forced]}")
            return forced
        return await self._planner.plan(message, history)

    async def _execute_plan(
        self,
        plan: list[PlannedStep],
        state: AgentState,
        tracker: CostTracker,
    ) -> None:
        seen_tools: set[str] = set()
        i     = 0
        steps = plan[: self._max_steps]
        saw_parallel   = False
        saw_sequential = False

        while i < len(steps):
            batch = [steps[i]]
            j     = i + 1
            while j < len(steps):
                dep = getattr(steps[j], "depends_on", None)
                if dep:
                    break
                batch.append(steps[j])
                j += 1

            if len(batch) > 1:
                has_ws = any(s.tool == "web_search" for s in batch)
                has_pr = any(s.tool == "python_repl" for s in batch)
                if has_ws and has_pr:
                    saw_sequential = True
                    # python_repl may need web/wikipedia output; do not run in parallel.
                    ordered = [s for s in batch if s.tool == "web_search"] + [
                        s for s in batch if s.tool != "web_search"
                    ]
                    for step in ordered:
                        tool = _TOOL_MAP.get(step.tool)
                        if not tool:
                            logger.warning(f"Unknown tool: {step.tool}")
                            continue
                        loop_key = f"{step.tool}:{step.input[:60]}"
                        if loop_key in seen_tools:
                            logger.warning(f"Loop detected, skipping: {loop_key}")
                            continue
                        seen_tools.add(loop_key)
                        tool_input = (
                            _prepare_python_input(step, state)
                            if step.tool == "python_repl" else step.input
                        )
                        result = await _run_with_retry(tool, tool_input, step.step_id)
                        state.tool_results.append(StepRecord(
                            step_id=step.step_id, tool=step.tool,
                            input=step.input, result=result,
                        ))
                        try:
                            tracker.check_budget()
                        except BudgetExceededError as e:
                            logger.error(str(e))
                            state.budget_exceeded = True
                            return
                else:
                    saw_parallel = True
                    logger.info(f"Parallel batch: {[s.tool for s in batch]}")
                    valid   = [s for s in batch if s.tool in _TOOL_MAP]
                    results = await asyncio.gather(
                        *[_run_with_retry(
                            _TOOL_MAP[s.tool],
                            _prepare_python_input(s, state) if s.tool == "python_repl" else s.input,
                            s.step_id,
                        )
                          for s in valid],
                        return_exceptions=False,
                    )
                    for step, result in zip(valid, results):
                        state.tool_results.append(StepRecord(
                            step_id=step.step_id, tool=step.tool,
                            input=step.input, result=result,
                        ))
            else:
                saw_sequential = True
                step = batch[0]
                tool = _TOOL_MAP.get(step.tool)
                if not tool:
                    logger.warning(f"Unknown tool: {step.tool}")
                    i = j
                    continue

                loop_key = f"{step.tool}:{step.input[:60]}"
                if loop_key in seen_tools:
                    logger.warning(f"Loop detected, skipping: {loop_key}")
                    i = j
                    continue
                seen_tools.add(loop_key)

                tool_input = _prepare_python_input(step, state) if step.tool == "python_repl" else step.input
                result = await _run_with_retry(tool, tool_input, step.step_id)
                state.tool_results.append(StepRecord(
                    step_id=step.step_id, tool=step.tool,
                    input=step.input, result=result,
                ))

            try:
                tracker.check_budget()
            except BudgetExceededError as e:
                logger.error(str(e))
                state.budget_exceeded = True
                return

            i = j

        if saw_parallel and saw_sequential:
            state.execution_mode = "mixed"
        elif saw_parallel:
            state.execution_mode = "parallel"
        else:
            state.execution_mode = "sequential"

    async def run(self, message: str, session_id: str | None = None) -> dict:
        start      = time.monotonic()
        session_id = session_id or str(uuid.uuid4())
        state      = AgentState(session_id=session_id, query=message)
        tracker    = CostTracker()

        history = await self._memory.get(session_id)
        plan    = await self._make_plan(message, history)
        logger.info(f"[{session_id}] Plan: {[s.tool for s in plan]}")

        state.plan_summary = " -> ".join(s.tool for s in plan)

        # Hard wall-clock cap on tool execution so a stuck tool or slow network
        # can never hang a request. Budget and timeout are the two hard fails;
        # both propagate to the API layer, which maps them to HTTP 402 / 504.
        await asyncio.wait_for(
            self._execute_plan(plan, state, tracker),
            timeout=self._timeout_s,
        )

        if state.budget_exceeded:
            raise BudgetExceededError(
                f"Budget cap exceeded during tool execution "
                f"(used ${tracker.total_cost_usd:.4f})"
            )

        reply = await self._synthesise(message, state, history, tracker)
        await self._memory.add(session_id, message, reply)

        latency = (time.monotonic() - start) * 1000
        logger.info(f"[{session_id}] Done in {latency:.0f}ms | cost=${tracker.total_cost_usd:.4f}")

        return {
            "reply":      reply,
            "session_id": session_id,
            "plan":       state.plan_summary,
            "steps":      [s.model_dump() for s in state.tool_results],
            "latency_ms": latency,
            "cost":       tracker.summary(),
        }

    async def stream(
        self, message: str, session_id: str | None = None
    ) -> AsyncIterator[dict]:
        start      = time.monotonic()
        session_id = session_id or str(uuid.uuid4())
        history    = await self._memory.get(session_id)
        plan       = await self._make_plan(message, history)
        state      = AgentState(session_id=session_id, query=message)
        tracker    = CostTracker()

        plan_tools         = [s.tool for s in plan]
        state.plan_summary = " -> ".join(plan_tools)

        # ── Event 1: plan ──────────────────────────────────────────
        yield {"type": "plan", "tools": plan_tools, "session_id": session_id}

        # ── Event 2: tool start / done ─────────────────────────────
        for step in plan[: self._max_steps]:
            tool = _TOOL_MAP.get(step.tool)
            if not tool:
                continue

            yield {
                "type":  "tool_start",
                "tool":  step.tool,
                "input": step.input[:120],
            }

            t0     = time.monotonic()
            result = await _run_with_retry(tool, step.input, step.step_id)
            ms     = (time.monotonic() - t0) * 1000

            state.tool_results.append(StepRecord(
                step_id=step.step_id, tool=step.tool,
                input=step.input, result=result,
            ))

            yield {
                "type":       "tool_done",
                "tool":       step.tool,
                "status":     result.status,
                "latency_ms": round(ms),
                "error":      result.error,
            }

            try:
                tracker.check_budget()
            except BudgetExceededError as e:
                yield {"type": "error", "message": str(e)}
                return

        # ── Event 3: synthesising ──────────────────────────────────
        yield {"type": "synthesising"}

        # Deterministic breadcrumb line so the ReAct chain is always visible,
        # then stream the LLM body after it.
        mode = getattr(state, "execution_mode", "sequential")
        breadcrumb = (
            f"_Query -> Plan -> Tool Calls ({mode}) -> "
            f"Observations -> Reflect -> Final Answer_\n\n"
        )
        yield {"type": "token", "content": breadcrumb}

        messages   = self._build_messages(message, state, history)
        stream_res = await self._client.chat.completions.create(
            model=self._model, messages=messages,
            stream=True, temperature=0.4,
        )

        full_reply  = breadcrumb
        token_count = 0
        async for chunk in stream_res:
            delta = chunk.choices[0].delta.content or ""
            if delta:
                full_reply  += delta
                token_count += 1
                yield {"type": "token", "content": delta}

        await self._memory.add(session_id, message, full_reply)

        # Estimated cost since streaming doesn't return usage
        estimated_tokens = len(full_reply.split()) * 1.3
        tracker._total_tokens      = int(estimated_tokens)
        tracker._total_cost_usd    = estimated_tokens * 0.000005

        latency = (time.monotonic() - start) * 1000

        # ── Event 4: done ──────────────────────────────────────────
        import json
        import datetime as dt

        def _serialise(obj):
            if isinstance(obj, dt.datetime):
                return obj.isoformat()
            if isinstance(obj, dt.date):
                return obj.isoformat()
            if isinstance(obj, dt.time):
                return obj.isoformat()
            raise TypeError(f"Not serializable: {type(obj)}")

        steps_clean = json.loads(
            json.dumps([s.model_dump() for s in state.tool_results], default=_serialise)
        )

        yield {
            "type": "done",
            "plan": state.plan_summary,
            "steps": steps_clean,
            "latency_ms": round(latency),
            "cost": tracker.summary(),
            "session_id": session_id,
        }

    async def get_history(self, session_id: str) -> list[dict]:
        return await self._memory.get(session_id)

    async def clear_history(self, session_id: str) -> None:
        await self._memory.clear(session_id)

    def _build_messages(
        self, message: str, state: AgentState, history: list[dict]
    ) -> list[dict]:
        def _fmt_step(s: StepRecord) -> str:
            r = s.result
            meta = r.metadata or {}
            fb = meta.get("fallback_from")
            status = r.status + (f" (fallback_from={fb})" if fb else "")
            body = r.output if r.status == "success" else (r.error or "no detail")
            return (
                f"[step {s.step_id}] tool={s.tool} status={status} "
                f"latency_ms={round(r.latency_ms)}\n"
                f"input: {s.input[:220]}\n"
                f"output: {body}"
            )

        tool_context = "\n\n".join(_fmt_step(s) for s in state.tool_results)
        plan_line    = state.plan_summary or "(no tools required)"
        exec_mode    = getattr(state, "execution_mode", "sequential")

        system_prompt = (
            "You are the LEC Intelligence OS - an expert AI assistant for "
            "London Export Corporation, specialising in UK-China trade, robotics, "
            "AI regulation, and strategic business intelligence.\n\n"
            f"Execution plan this turn: {plan_line}\n"
            f"Execution mode this turn: {exec_mode}\n\n"
            "OUTPUT FORMAT (MANDATORY) - reply with EXACTLY these 6 sections "
            "in this order, using the headers shown verbatim (do not add, "
            "rename, or omit any header; do not add any preamble, breadcrumb, "
            "or italic topic line - the server prepends the breadcrumb):\n\n"
            "## Query\n"
            "One short line restating the user's question.\n\n"
            "## Plan\n"
            "One bullet per tool in the order it was scheduled, in the form:\n"
            "- <tool_name>: <WHY this tool was chosen>\n"
            "Do NOT add a 'Plan: <summary>' line - the ## Plan header itself "
            "is the label, and the tool list is already shown separately by "
            "the UI. Just the bullets.\n\n"
            f"## Tool Calls ({exec_mode})\n"
            "One bullet per executed step, copied verbatim from the Tool "
            "Results block below. Format:\n"
            "- step <id> | tool=<name> | status=<success|error[; fallback_from=X]> "
            "| latency=<ms>ms\n\n"
            "## Observations\n"
            "One bullet per tool: the single most important fact, number, or "
            "snippet extracted from that tool's output. Quote numbers exactly; "
            "do NOT invent values.\n\n"
            "## Reflect\n"
            "1-3 sentences: did the tools give us enough to answer? which "
            "fallbacks (if any) were triggered and why? any gaps or caveats "
            "the user should know about?\n\n"
            "## Final Answer\n"
            "The concise, direct answer to the user, grounded strictly in the "
            "Observations above. No padding, no repetition of prior sections.\n\n"
            "RULES:\n"
            "1. Follow the 6-section format exactly. Never omit a section, "
            "never add new ones, never write any text (breadcrumb, intro, or "
            "'Plan: ...' line) before ## Query, and never repeat the plan "
            "summary inside ## Plan - the bullets ARE the plan.\n"
            "2. Base every factual claim strictly on the Tool Results block; "
            "do NOT invent numbers, dates, or sources.\n"
            "3. If a tool returned status=error and no fallback was used, say "
            "so explicitly in Reflect and degrade gracefully in Final Answer.\n"
            "4. Keep each section tight - Plan, Tool Calls, and Observations "
            "are bullet lists, not paragraphs.\n\n"
            f"Tool Results:\n{tool_context or 'None - answer from training knowledge and state that explicitly in Reflect.'}"
        )
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history[-10:])
        messages.append({"role": "user", "content": message})
        return messages

    async def _synthesise(
        self,
        message: str,
        state: AgentState,
        history: list[dict],
        tracker: CostTracker,
    ) -> str:
        if getattr(state, "budget_exceeded", False):
            return "Request cancelled: token budget exceeded."
        messages = self._build_messages(message, state, history)
        response = await self._client.chat.completions.create(
            model=self._model, messages=messages,
            temperature=0.4, max_tokens=2000,
        )
        tracker.record(response.usage)
        body = response.choices[0].message.content or ""
        mode = getattr(state, "execution_mode", "sequential")
        breadcrumb = (
            f"_Query -> Plan -> Tool Calls ({mode}) -> "
            f"Observations -> Reflect -> Final Answer_\n\n"
        )
        return breadcrumb + body.lstrip()