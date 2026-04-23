"""
LEC Intelligence OS — Cost Ledger
Enterprise-grade token and cost tracking with hard budget enforcement.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from loguru import logger
from pydantic import BaseModel


class CostEntry(BaseModel):
    timestamp: datetime
    node: str
    operation: str
    model: str
    tokens_in: int
    tokens_out: int
    cost_usd: float


class BudgetExceededError(Exception):
    def __init__(self, spent: float, cap: float) -> None:
        self.spent = spent
        self.cap = cap
        super().__init__(f"Budget exceeded: ${spent:.4f} spent > ${cap:.4f} cap")


class CostLedger:
    PRICING: dict[str, dict[str, float]] = {
        "gpt-4o":                    {"in": 0.0025 / 1000, "out": 0.010 / 1000},
        "gpt-4o-mini":               {"in": 0.00015 / 1000, "out": 0.0006 / 1000},
        "text-embedding-3-small":    {"in": 0.00002 / 1000, "out": 0.0},
        "tavily_search":             {"in": 0.001, "out": 0.0},
    }

    def __init__(self, budget_cap_usd: float = 0.50) -> None:
        self.entries: list[CostEntry] = []
        self.total_cost_usd: float = 0.0
        self.budget_cap_usd = budget_cap_usd

    def calculate_cost(self, model: str, tokens_in: int, tokens_out: int = 0) -> float:
        pricing = self.PRICING.get(model, self.PRICING["gpt-4o-mini"])
        if model == "tavily_search":
            return pricing["in"]
        return (tokens_in * pricing["in"]) + (tokens_out * pricing["out"])

    def record(self, entry: CostEntry) -> None:
        self.entries.append(entry)
        self.total_cost_usd += entry.cost_usd
        logger.info(
            f"cost_entry node={entry.node} model={entry.model} "
            f"cost=${entry.cost_usd:.6f} total=${self.total_cost_usd:.6f}"
        )

    def check_budget(self) -> bool:
        return self.total_cost_usd < self.budget_cap_usd

    def assert_budget(self) -> None:
        if not self.check_budget():
            raise BudgetExceededError(self.total_cost_usd, self.budget_cap_usd)

    def get_breakdown(self) -> dict[str, Any]:
        breakdown: dict[str, float] = {}
        for entry in self.entries:
            breakdown[entry.node] = breakdown.get(entry.node, 0.0) + entry.cost_usd
        return {
            "per_node": breakdown,
            "total_usd": self.total_cost_usd,
            "cap_usd": self.budget_cap_usd,
            "remaining_usd": self.budget_cap_usd - self.total_cost_usd,
            "utilisation_pct": round(self.total_cost_usd / self.budget_cap_usd * 100, 1),
        }

    def project_cost_per_1000_queries(self) -> float:
        if not self.entries:
            return 0.0
        return round(self.total_cost_usd * 1000, 4)