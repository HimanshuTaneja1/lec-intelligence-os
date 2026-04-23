"""LEC Intelligence OS — BaseTool Abstract Class"""
from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from typing import Any

from agent.state import ToolResult


class BaseTool(ABC):
    name: str = "base_tool"
    description: str = "Base tool"
    cost_per_call: float = 0.0

    @abstractmethod
    async def run(self, **kwargs: Any) -> ToolResult:
        ...

    def get_fingerprint(self, kwargs: dict[str, Any]) -> str:
        raw = self.name + json.dumps(kwargs, sort_keys=True, default=str)
        return hashlib.sha256(raw.encode()).hexdigest()[:16]