# LEC Intelligence OS — Written Report

**Assignment 2 · Production Agentic System** · ≤2 pages · Author: Himanshu

---

## 1. What I built

A production agentic system that answers multi-step UK-China trade queries through an explicit **ReAct loop**: `query → plan → tool calls (sequential | parallel) → observations → reflect → final answer`. Six tools are wired in (`web_search`, `python_repl`, `knowledge_base`, `document_qa`, `wikipedia`, `calendar_email`) — comfortably above the ≥5 bar. Stack: **FastAPI (async) + Next.js 16 + OpenAI GPT-4o + Tavily**, with JWT auth, Server-Sent Events streaming, Loguru structured logging, and a RestrictedPython sandbox for the Python REPL.

A deterministic **keyword planner** classifies the query and decides the order of tool calls; **independent** tools run concurrently via `asyncio.gather`, while any batch that mixes `web_search` + `python_repl` is forced sequential so the calculator can consume freshly-scraped numbers. Every LLM call is metered in tokens and USD by `agent/cost_tracker.py`; when `BUDGET_USD` (default 0.10) is exceeded the runner raises `BudgetExceededError` and the API returns **HTTP 402** — a hard cap, not a soft warning. Infinite loops are prevented by a `max_iterations=6` guard plus a per-request `timeout_s=30` in the runner.

## 2. What broke, and what I did about it

Building this at speed produced a long and honest list of failures — each fixed with evidence, not hope.

| # | Failure | Root cause | Fix |
|---|---|---|---|
| 1 | `python_repl` tool silently skipped | Tool was registered as `calculator` but planner emitted `python_repl` | Renamed `PythonREPLTool.name` and updated registry in `tools/__init__.py` |
| 2 | `NameError` in REPL on compositional queries | Keyword planner was force-feeding raw natural language to the sandbox | Let the LLM planner generate Python; keyword planner only handles obvious single-tool cases |
| 3 | `web_search` swallowing missing-API-key errors | Returned `status="success"` with an error string in the payload | Return `status="error"` so the fallback chain (→ `wikipedia`) actually triggers |
| 4 | Compositional queries still failing with undefined vars | Search results weren't being spliced into the REPL's local namespace | `_prepare_python_input` now extracts numeric tokens from `web_search` / `wikipedia` / `knowledge_base` output and layers `OFFLINE_FALLBACK_*` env vars as a last resort |
| 5 | Windows `UnicodeEncodeError` crash on every log line | Loguru + default `cp1252` console choking on `→`, `…`, `✅`, `—` | ASCII-ified logs across `api/main.py`, `agent/*.py`, `eval/*.py`; Loguru config forced to non-colour, non-serialised output |
| 6 | Duplicate "Plan" header in the assistant reply | LLM was paraphrasing the requested breadcrumb and also echoing `Plan:` inside `## Plan` | Server now **deterministically prepends** `_Query -> Plan -> Tool Calls (<mode>) -> Observations -> Reflect -> Final Answer_` in both `_synthesise` and `stream`; `_build_messages` dropped the redundant line and the `## Tool Calls` header now embeds the actual execution mode |
| 7 | Leaked `.env` with real API keys in repo | Not in `.gitignore` | Deleted the file, sanitised `.env.example`, added to `.gitignore` |
| 8 | `SpeechRecognition` type missing in Next build | Web Speech API has no official DOM typings | Added `frontend/speech-recognition.d.ts` with minimal shims |
| 9 | Stale Dockerfile/Makefile/draft notes | Referenced non-existent modules | Deleted |

## 3. What I learnt

- **Determinism at the boundaries, creativity in the middle.** Letting the LLM write the narrative is fine; letting it write the structure (section headers, breadcrumbs, tool names) is a source of endless regressions. The fix in item #6 — prepending the breadcrumb server-side — collapsed an entire class of flaky tests.
- **Parallel is a correctness decision, not a performance decision.** My first cut ran every independent step in parallel. That broke compositional arithmetic because `python_repl` fired before `web_search` had returned the numbers. I now detect the dependency in `_execute_plan` and downgrade to sequential; `state.execution_mode` is surfaced in the UI so reviewers can see exactly what happened.
- **Cost tracking must be enforced at the call site, not logged after the fact.** `cost_tracker.py` checks the cap *before* each LLM/tool call, which is the only way a hard budget actually holds under retries and fallbacks.
- **Evaluation rigour beats demo polish.** A 10/10 run on a 10-query suite feels great until you realise your ablation prompt swaps only two words — so I now run `eval/ablation.py` with two meaningfully different system prompts (minimal vs structured ReAct) and report the delta honestly. On this rubric the pass-rate delta happens to be 0.0 pp, which is itself a finding: the grader is keyword-based, so it cannot distinguish "answer in prose" from "answer in 6 auditable sections". A rubric that scored groundedness would separate them.

## 4. What didn't work / current limitations

- **Conversation memory is in-process (RAM)**. Works for one user; will not survive a restart or a second Uvicorn worker. Redis is the obvious next step (see `NEXT.md`).
- **Budget tracker is per-request, not per-user.** A user can exhaust the global budget for everyone else. Needs a per-JWT accounting row.
- **`document_qa` uses an in-memory vector store seeded from a small sample corpus.** Good enough for the assignment, not enough for real document ingestion.
- **No retry backoff on OpenAI 429s yet** — I rely on the error-path fallback to `wikipedia`, which is not a substitute for a proper tenacity policy.
- **`ablation.py` runs the two prompts sequentially**, which is slow. Not a correctness issue, just a nice-to-have.
- **Streaming endpoint (`/agent/chat?stream=true`) is a degraded path.** `AgentRunner.stream` runs tools sequentially only, does not reuse `_execute_plan`, and skips `_prepare_python_input` — so compositional queries (search → REPL) will not splice the scraped rate into the calculator when streamed. The non-streaming POST is canonical; the SSE path is a demo affordance for the UI. Fix is to drive the stream events from inside `_execute_plan` via an `asyncio.Queue`, documented in `NEXT.md` scope.

## 5. Numbers, not vibes

- **10/10 PASS** on the graded eval suite (`eval/run_eval.py`), producing `eval_report.md` with per-query latency, tokens, and cost.
- **Prompt A vs Prompt B ablation**: success-rate delta and cost delta documented in `SUBMISSION.md §Hard-Mode Write-Up` with the exact two prompt texts.
- **Worst-handled query types** are enumerated in `SUBMISSION.md` (compositional arithmetic > news/real-time > analytical comparison > factual lookup). I don't hide them.
- **100-concurrent-user failure modes**: 8 concrete bottlenecks (OpenAI RPM, Tavily RPS, in-memory session store, single Uvicorn worker, global budget tracker, no HTTP pool, SSE back-pressure, JWT user list) each with a named fix in `SUBMISSION.md`.

---

*This report is the honest version. The polished version lives in `SUBMISSION.md`.*
