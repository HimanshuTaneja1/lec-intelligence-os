"""
LEC Intelligence OS — KnowledgeBaseTool
NL→SQL over LEC's SQLite database.
SELECT-only, validated queries, full auditability.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from datetime import datetime

import aiosqlite
import sqlparse
from loguru import logger
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from agent.state import ToolResult
from tools.base import BaseTool

_SCHEMA = """
companies(id, name, sector, funding_gbp, founded_year, hq_city)
regulations(id, name, jurisdiction, status, effective_date, summary)
ai_models(id, name, provider, release_date, context_window, cost_per_1k_tokens)
lec_divisions(id, name, focus, key_markets, active_since)
"""

_SYSTEM_PROMPT = f"""You convert natural language questions to SQLite SELECT queries.
Database schema:
{_SCHEMA}
Rules:
- Return ONLY the SQL query, no explanation, no markdown
- Use SELECT only — never INSERT, UPDATE, DELETE, DROP, ALTER
- Use exact column names from schema
- For text searches use LIKE '%term%'
- Always include LIMIT 20 unless user asks for specific count
"""


class KnowledgeBaseTool(BaseTool):
    name = "knowledge_base"
    description = (
        "Query LEC's structured database. Contains: companies (UK & Chinese AI/robotics firms), "
        "regulations (UK AI Act, UKCA, NSIB Act, GDPR), AI models (pricing, specs), "
        "LEC divisions (Beverages, Robotics, Industries, Capital)."
    )

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path or os.environ.get("DB_PATH", "data/lec_intelligence.db")
        self._client = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=3))
    async def _nl_to_sql(self, query: str) -> str:
        response = await self._client.chat.completions.create(
            model=os.environ.get("MODEL_FAST", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": query},
            ],
            temperature=0,
            max_tokens=200,
        )
        return (
            response.choices[0].message.content
            .strip()
            .replace("```sql", "")
            .replace("```", "")
            .strip()
        )

    def _validate_sql(self, sql: str) -> tuple[bool, str]:
        parsed = sqlparse.parse(sql)
        if not parsed:
            return False, "Could not parse SQL"
        stmt = parsed[0]
        if stmt.get_type() != "SELECT":
            return False, f"Only SELECT allowed, got: {stmt.get_type()}"
        forbidden = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "CREATE", "--", "ATTACH"]
        sql_upper = sql.upper()
        for kw in forbidden:
            if kw in sql_upper:
                return False, f"Forbidden keyword: {kw}"
        return True, ""

    async def run(self, query: str, step_id: int = 0) -> ToolResult:
        start = time.monotonic()
        try:
            sql = await self._nl_to_sql(query)
            valid, reason = self._validate_sql(sql)
            if not valid:
                return ToolResult(
                    tool_name=self.name, step_id=step_id,
                    status="error", error=f"SQL validation failed: {reason} | SQL: {sql}",
                    latency_ms=(time.monotonic() - start) * 1000,
                    timestamp=datetime.utcnow(),
                )

            async with aiosqlite.connect(self.db_path) as db:
                db.row_factory = aiosqlite.Row
                async with db.execute(sql) as cursor:
                    rows = await cursor.fetchall()
                    data = [dict(row) for row in rows]

            output = json.dumps(
                {"query": query, "sql": sql, "rows": data, "count": len(data)},
                indent=2, default=str,
            )
            latency = (time.monotonic() - start) * 1000
            logger.info(f"KnowledgeBase: {len(data)} rows ({latency:.0f}ms)")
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