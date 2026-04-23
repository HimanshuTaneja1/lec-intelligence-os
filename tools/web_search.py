"""
LEC Intelligence OS — WebSearchTool
Uses Tavily Search API for reliable real-time results.
"""
from __future__ import annotations

import asyncio
import os
import time
from datetime import datetime

from loguru import logger
from tavily import TavilyClient

from agent.state import ToolResult
from tools.base import BaseTool


class WebSearchTool(BaseTool):
    name = "web_search"
    description = (
        "Search the web for current news, events, prices, rates, and recent "
        "developments. Use for anything requiring up-to-date information. "
        "Especially useful for UK-China trade news, market data, and LEC-relevant headlines."
    )

    def __init__(self) -> None:
        self._api_key = os.environ.get("TAVILY_API_KEY", "")

    def _search_sync(self, query: str) -> str:
        if not self._api_key:
            return "Error: TAVILY_API_KEY not set."
        client = TavilyClient(api_key=self._api_key)
        response = client.search(query, max_results=5, search_depth="advanced")
        results = response.get("results", [])
        if not results:
            return "No search results found."
        output = []
        for i, r in enumerate(results, 1):
            title = r.get("title", "")
            content = r.get("content", "")
            url = r.get("url", "")
            output.append(f"{i}. **{title}**\n{content}\nURL: {url}")
        return "\n\n".join(output)

    async def run(self, query: str, step_id: int = 0) -> ToolResult:
        start = time.monotonic()
        try:
            output = await asyncio.to_thread(self._search_sync, query)
            latency = (time.monotonic() - start) * 1000
            if output.startswith("Error:"):
                return ToolResult(
                    tool_name=self.name, step_id=step_id,
                    status="error", error=output,
                    latency_ms=latency, timestamp=datetime.utcnow(),
                )
            logger.info(f"WebSearch (Tavily): '{query}' ({latency:.0f}ms)")
            return ToolResult(
                tool_name=self.name, step_id=step_id,
                status="success", output=output,
                latency_ms=latency, timestamp=datetime.utcnow(),
            )
        except Exception as e:
            return ToolResult(
                tool_name=self.name, step_id=step_id,
                status="error", error=f"{type(e).__name__}: {e}",
                latency_ms=(time.monotonic() - start) * 1000,
                timestamp=datetime.utcnow(),
            )