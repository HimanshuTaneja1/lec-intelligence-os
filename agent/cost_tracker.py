"""Token + cost tracking with hard budget cap."""
from __future__ import annotations
import os
from dataclasses import dataclass, field

GPT4O_INPUT  = 0.000005   # $5 per 1M tokens
GPT4O_OUTPUT = 0.000015   # $15 per 1M tokens

BUDGET_USD = float(os.environ.get("BUDGET_USD", "0.10"))

@dataclass
class CostTracker:
    prompt_tokens:     int   = 0
    completion_tokens: int   = 0
    total_cost_usd:    float = 0.0
    _calls:            list  = field(default_factory=list)

    def record(self, usage) -> None:
        pt = usage.prompt_tokens
        ct = usage.completion_tokens
        cost = pt * GPT4O_INPUT + ct * GPT4O_OUTPUT
        self.prompt_tokens     += pt
        self.completion_tokens += ct
        self.total_cost_usd    += cost
        self._calls.append({"prompt": pt, "completion": ct, "cost": cost})

    def check_budget(self) -> None:
        if self.total_cost_usd > BUDGET_USD:
            raise BudgetExceededError(
                f"Budget cap ${BUDGET_USD:.2f} exceeded "
                f"(used ${self.total_cost_usd:.4f})"
            )

    def summary(self) -> dict:
        return {
            "prompt_tokens":     self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens":      self.prompt_tokens + self.completion_tokens,
            "total_cost_usd":    round(self.total_cost_usd, 6),
            "budget_usd":        BUDGET_USD,
            "budget_remaining":  round(BUDGET_USD - self.total_cost_usd, 6),
        }

class BudgetExceededError(Exception):
    pass