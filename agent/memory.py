"""
LEC Intelligence OS — ConversationMemory
Redis-backed with in-memory fallback. Stores per-session chat history.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict

from loguru import logger

_MAX_HISTORY = int(os.environ.get("MAX_HISTORY_TURNS", "20"))


class ConversationMemory:
    def __init__(self) -> None:
        self._redis = None
        self._local: dict[str, list[dict]] = defaultdict(list)
        self._try_connect_redis()

    def _try_connect_redis(self) -> None:
        redis_url = os.environ.get("REDIS_URL", "")
        if not redis_url:
            logger.info("No REDIS_URL set - using in-memory conversation store.")
            return
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(redis_url, decode_responses=True)
            logger.info(f"ConversationMemory connected to Redis: {redis_url}")
        except Exception as e:
            logger.warning(f"Redis connection failed: {e} - falling back to in-memory.")

    async def get(self, session_id: str) -> list[dict]:
        if self._redis:
            try:
                raw = await self._redis.get(f"lec:session:{session_id}")
                return json.loads(raw) if raw else []
            except Exception as e:
                logger.warning(f"Redis get error: {e}")
        return list(self._local[session_id])

    async def add(self, session_id: str, user_msg: str, assistant_msg: str) -> None:
        history = await self.get(session_id)
        history.append({"role": "user", "content": user_msg})
        history.append({"role": "assistant", "content": assistant_msg})
        history = history[-(_MAX_HISTORY * 2):]

        if self._redis:
            try:
                await self._redis.set(
                    f"lec:session:{session_id}",
                    json.dumps(history),
                    ex=86400,
                )
                return
            except Exception as e:
                logger.warning(f"Redis set error: {e}")
        self._local[session_id] = history

    async def clear(self, session_id: str) -> None:
        if self._redis:
            try:
                await self._redis.delete(f"lec:session:{session_id}")
                return
            except Exception as e:
                logger.warning(f"Redis delete error: {e}")
        self._local.pop(session_id, None)