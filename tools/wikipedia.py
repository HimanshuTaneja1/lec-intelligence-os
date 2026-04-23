"""
LEC Intelligence OS — WikipediaLookupTool
Async wrapper over wikipedia-api with entity disambiguation.
"""
from __future__ import annotations

import asyncio
import os
import time
from datetime import datetime

import numpy as np
import wikipediaapi
from loguru import logger
from openai import AsyncOpenAI

from agent.state import ToolResult
from tools.base import BaseTool


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    va, vb = np.array(a), np.array(b)
    denom = np.linalg.norm(va) * np.linalg.norm(vb)
    return float(np.dot(va, vb) / denom) if denom > 0 else 0.0


class WikipediaLookupTool(BaseTool):
    name = "wikipedia"
    description = (
        "Look up factual information on Wikipedia. Returns article summary, "
        "key facts, and URL. Handles disambiguation automatically."
    )

    def __init__(self) -> None:
        self._wiki = wikipediaapi.Wikipedia(
            user_agent="LEC-Intelligence-OS/1.0",
            language="en",
        )
        self._client = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))

    def _fetch_page_sync(self, title: str) -> dict | None:
        page = self._wiki.page(title)
        if not page.exists():
            return None
        sections = list(page.sections)[:3]
        section_text = " ".join(
            s.text[:300] for s in sections if s.text
        )
        return {
            "title": page.title,
            "summary": page.summary[:1000],
            "url": page.fullurl,
            "section_preview": section_text[:500],
        }

    async def _embed(self, text: str) -> list[float]:
        response = await self._client.embeddings.create(
            model="text-embedding-3-small",
            input=text[:512],
        )
        return response.data[0].embedding

    async def run(self, query: str, step_id: int = 0) -> ToolResult:
        start = time.monotonic()
        try:
            page_data = await asyncio.to_thread(self._fetch_page_sync, query)

            if page_data is None:
                candidates = [query, f"{query} (technology)", f"{query} (company)"]
                query_emb = await self._embed(query)
                best, best_score = None, -1.0
                for candidate in candidates:
                    data = await asyncio.to_thread(self._fetch_page_sync, candidate)
                    if data:
                        cand_emb = await self._embed(data["summary"][:200])
                        score = _cosine_similarity(query_emb, cand_emb)
                        if score > best_score:
                            best_score, best = score, data
                page_data = best

            if not page_data:
                return ToolResult(
                    tool_name=self.name, step_id=step_id,
                    status="error", error=f"No Wikipedia article found for: {query}",
                    latency_ms=(time.monotonic() - start) * 1000,
                    timestamp=datetime.utcnow(),
                )

            output = (
                f"**{page_data['title']}**\n"
                f"URL: {page_data['url']}\n\n"
                f"{page_data['summary']}\n\n"
                f"Additional context: {page_data['section_preview']}"
            )
            latency = (time.monotonic() - start) * 1000
            logger.info(f"Wikipedia: '{page_data['title']}' ({latency:.0f}ms)")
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