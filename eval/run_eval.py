"""
LEC Intelligence OS — Evaluation Harness
10 graded multi-step queries with automated success scoring.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, UTC
from typing import Callable

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

from agent.runner import AgentRunner


# ─── Grading helpers ────────────────────────────────────────────────────────

def contains_all(keywords: list[str]) -> Callable[[str], bool]:
    def check(reply: str) -> bool:
        r = reply.lower()
        return all(kw.lower() in r for kw in keywords)
    return check

def contains_any(keywords: list[str]) -> Callable[[str], bool]:
    def check(reply: str) -> bool:
        r = reply.lower()
        return any(kw.lower() in r for kw in keywords)
    return check

def contains_number() -> Callable[[str], bool]:
    import re
    def check(reply: str) -> bool:
        return bool(re.search(r"\d[\d,\.]+", reply))
    return check

def min_length(n: int) -> Callable[[str], bool]:
    return lambda reply: len(reply.strip()) >= n

def plan_stated() -> Callable[[dict], bool]:
    """Check that the agent stated its plan (present in response dict)."""
    def check(result: dict) -> bool:
        return bool(result.get("plan")) or "plan:" in result.get("reply", "").lower()
    return check

def cost_tracked() -> Callable[[dict], bool]:
    def check(result: dict) -> bool:
        cost = result.get("cost", {})
        return cost.get("total_tokens", 0) > 0
    return check


# ─── Test suite ─────────────────────────────────────────────────────────────

@dataclass
class EvalCase:
    id:          int
    category:    str
    query:       str
    criteria:    list[Callable]          # functions that take reply str
    meta_checks: list[Callable] = field(default_factory=list)   # functions that take full result dict
    notes:       str = ""


EVAL_SUITE: list[EvalCase] = [
    EvalCase(
        id=1, category="factual",
        query="What is the current UK corporation tax rate?",
        criteria=[contains_any(["25%", "25 percent", "corporation tax"]), min_length(80)],
        meta_checks=[plan_stated()],
        notes="Basic factual — web search expected",
    ),
    EvalCase(
        id=2, category="computational",
        query="Calculate the total import duty on £750,000 of goods at 12% tariff rate, then add 20% VAT on the final value.",
        criteria=[contains_number(), contains_any(["90,000", "90000", "vat", "duty"]), min_length(100)],
        meta_checks=[plan_stated(), cost_tracked()],
        notes="Multi-step calculation — python_repl expected",
    ),
    EvalCase(
        id=3, category="news",
        query="What are the latest UK-China trade developments in 2026?",
        criteria=[contains_any(["china", "uk", "trade", "2026"]), min_length(150)],
        meta_checks=[plan_stated()],
        notes="Live news — Tavily web search expected",
    ),
    EvalCase(
        id=4, category="compositional",
        query="Search for current GBP to CNY exchange rate and then calculate how much 1 million GBP is worth in CNY.",
        criteria=[contains_number(), contains_any(["cny", "yuan", "rmb", "renminbi"]), min_length(100)],
        meta_checks=[plan_stated(), cost_tracked()],
        notes="Web search + calculation chained",
    ),
    EvalCase(
        id=5, category="analytical",
        query="What are the main risks for UK exporters trading with China in 2026?",
        criteria=[contains_any(["risk", "tariff", "sanction", "regulation", "currency"]), min_length(200)],
        meta_checks=[plan_stated()],
        notes="Analytical — should use web search + synthesis",
    ),
    EvalCase(
        id=6, category="computational",
        query="If a UK company exports £2.5 million of goods annually and faces a 15% tariff increase, what is the additional annual cost? Show the working.",
        criteria=[contains_number(), contains_any(["375,000", "375000", "£375"]), min_length(100)],
        meta_checks=[plan_stated(), cost_tracked()],
        notes="Single calculation with clear expected answer",
    ),
    EvalCase(
        id=7, category="factual",
        query="What is the UK's current trade deficit or surplus with China?",
        criteria=[contains_any(["deficit", "surplus", "billion", "trade"]), min_length(100)],
        meta_checks=[plan_stated()],
        notes="Factual + numeric — web search",
    ),
    EvalCase(
        id=8, category="compositional",
        query="Find the latest Bank of England base rate and calculate monthly interest on a £500,000 business loan.",
        criteria=[contains_number(), contains_any(["interest", "monthly", "bank of england", "base rate"]), min_length(100)],
        meta_checks=[plan_stated(), cost_tracked()],
        notes="Web search for rate + calculation",
    ),
    EvalCase(
        id=9, category="analytical",
        query="Compare the advantages of exporting to China via Hong Kong versus direct mainland China entry for a UK robotics company.",
        criteria=[contains_any(["hong kong", "mainland", "advantage", "tariff", "regulation"]), min_length(200)],
        meta_checks=[plan_stated()],
        notes="Comparative analysis — knowledge + web",
    ),
    EvalCase(
        id=10, category="compositional",
        query="What is the current UK inflation rate? Then calculate the real value of a £1,000,000 contract signed 3 years ago in today's money.",
        criteria=[contains_number(), contains_any(["inflation", "real value", "£", "today"]), min_length(150)],
        meta_checks=[plan_stated(), cost_tracked()],
        notes="Live data + computation chain",
    ),
]


# ─── Runner ─────────────────────────────────────────────────────────────────

@dataclass
class EvalResult:
    case_id:        int
    category:       str
    query:          str
    reply:          str
    plan:           str
    cost:           dict
    latency_ms:     float
    criteria_pass:  list[bool]
    meta_pass:      list[bool]
    success:        bool
    partial:        bool
    notes:          str
    error:          str = ""


async def run_case(runner: AgentRunner, case: EvalCase) -> EvalResult:
    try:
        result = await runner.run(case.query, session_id=f"eval-{case.id}")
        reply  = result.get("reply", "")
        plan   = result.get("plan",  "")
        cost   = result.get("cost",  {})
        lat    = result.get("latency_ms", 0)

        c_pass = [fn(reply)  for fn in case.criteria]
        m_pass = [fn(result) for fn in case.meta_checks]

        passed  = sum(c_pass) + sum(m_pass)
        total   = len(c_pass) + len(m_pass)
        success = passed == total
        partial = 0 < passed < total

        return EvalResult(
            case_id=case.id, category=case.category,
            query=case.query, reply=reply, plan=plan,
            cost=cost, latency_ms=lat,
            criteria_pass=c_pass, meta_pass=m_pass,
            success=success, partial=partial, notes=case.notes,
        )
    except Exception as e:
        return EvalResult(
            case_id=case.id, category=case.category,
            query=case.query, reply="", plan="", cost={},
            latency_ms=0, criteria_pass=[], meta_pass=[],
            success=False, partial=False, notes=case.notes, error=str(e),
        )


async def run_eval(prompt_version: str = "B") -> None:
    print(f"\n{'='*60}")
    print(f"  LEC Intelligence OS - Evaluation Run")
    print(f"  Prompt version: {prompt_version}")
    print(f"  Time: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"{'='*60}\n")

    runner  = AgentRunner()
    results = []

    for case in EVAL_SUITE:
        print(f"[{case.id:02d}/{len(EVAL_SUITE)}] {case.category.upper():14s} {case.query[:65]}...")
        r = await run_case(runner, case)
        results.append(r)

        status = "PASS" if r.success else ("PART" if r.partial else "FAIL")
        cost_s = f"${r.cost.get('total_cost_usd', 0):.4f}" if r.cost else "n/a"
        print(f"           {status}  |  {r.latency_ms:.0f}ms  |  cost {cost_s}")
        if r.error:
            print(f"           ERROR: {r.error}")
        print()

    # ── Summary ─────────────────────────────────────────────────────────────
    n          = len(results)
    n_pass     = sum(1 for r in results if r.success)
    n_partial  = sum(1 for r in results if r.partial)
    n_fail     = sum(1 for r in results if not r.success and not r.partial)
    success_rt = n_pass / n * 100
    total_cost = sum(r.cost.get("total_cost_usd", 0) for r in results)
    avg_lat    = sum(r.latency_ms for r in results) / n

    print(f"\n{'='*60}")
    print(f"  RESULTS  (prompt_version={prompt_version})")
    print(f"{'='*60}")
    print(f"  Total queries : {n}")
    print(f"  Pass          : {n_pass}  ({success_rt:.0f}%)")
    print(f"  Partial       : {n_partial}")
    print(f"  Fail          : {n_fail}")
    print(f"  Avg latency   : {avg_lat:.0f}ms")
    print(f"  Total cost    : ${total_cost:.4f}")
    print(f"{'='*60}\n")

    # ── Category breakdown ───────────────────────────────────────────────────
    cats: dict[str, list] = {}
    for r in results:
        cats.setdefault(r.category, []).append(r.success)
    print("  By category:")
    for cat, passes in cats.items():
        pct = sum(passes) / len(passes) * 100
        print(f"    {cat:16s}  {sum(passes)}/{len(passes)}  ({pct:.0f}%)")

    # ── Save JSON report ─────────────────────────────────────────────────────
    report = {
        "prompt_version": prompt_version,
        "timestamp":      datetime.now(UTC).isoformat(),
        "summary": {
            "total": n, "pass": n_pass, "partial": n_partial,
            "fail": n_fail, "success_rate": success_rt,
            "avg_latency_ms": avg_lat, "total_cost_usd": total_cost,
        },
        "results": [
            {
                "id": r.case_id, "category": r.category,
                "query": r.query[:80], "success": r.success,
                "partial": r.partial, "plan": r.plan,
                "latency_ms": r.latency_ms,
                "cost": r.cost, "error": r.error,
                "criteria_pass": r.criteria_pass,
                "meta_pass": r.meta_pass,
            }
            for r in results
        ],
    }
    fname = f"eval/report_v{prompt_version}_{datetime.now(UTC).strftime('%Y%m%d_%H%M')}.json"
    with open(fname, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\n  Report saved -> {fname}\n")


if __name__ == "__main__":
    version = sys.argv[1] if len(sys.argv) > 1 else "B"
    asyncio.run(run_eval(version))