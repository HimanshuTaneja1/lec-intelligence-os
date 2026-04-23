"""Agent Chat Router.

Provides endpoints for chat interactions with the AI agent.
Supports both streaming (SSE) and non-streaming responses.

Endpoints:
    POST /chat: Send message to agent (streaming or non-streaming)
    GET /history/{session_id}: Retrieve conversation history
    DELETE /history/{session_id}: Clear conversation history

Streaming Implementation:
    - Uses Server-Sent Events (SSE) for real-time updates
    - Supports tool execution tracking
    - Token-by-token LLM streaming

Authentication:
    - Requires valid JWT token in Authorization header
    - Token validated via get_current_user dependency
"""
from __future__ import annotations

import asyncio
import json
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agent.cost_tracker import BudgetExceededError
from agent.runner import AgentRunner
from api.dependencies import get_current_user

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    stream: bool = False


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    steps: list[dict] = []
    plan: str = ""
    latency_ms: float
    cost: dict = {}


def _get_runner() -> AgentRunner:
    return AgentRunner()


@router.post("/chat")
async def chat(
    req: ChatRequest,
    user: dict = Depends(get_current_user),
    runner: AgentRunner = Depends(_get_runner),
):
    if not req.message.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Message cannot be empty.",
        )

    if req.stream:
        async def event_stream():
            try:
                async for event in runner.stream(req.message, req.session_id):
                    yield f"data: {json.dumps(event)}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            finally:
                yield "data: [DONE]\n\n"

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    try:
        result = await runner.run(req.message, req.session_id)
    except BudgetExceededError as e:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=str(e),
        )
    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Agent run exceeded the configured timeout.",
        )

    return {
        "reply":      result["reply"],
        "session_id": result["session_id"],
        "steps":      result.get("steps", []),
        "plan":       result.get("plan", ""),
        "latency_ms": result.get("latency_ms", 0.0),
        "cost":       result.get("cost", {}),
    }


@router.get("/history/{session_id}")
async def get_history(
    session_id: str,
    user: dict = Depends(get_current_user),
    runner: AgentRunner = Depends(_get_runner),
):
    history = await runner.get_history(session_id)
    return {"session_id": session_id, "messages": history}


@router.delete("/history/{session_id}")
async def clear_history(
    session_id: str,
    user: dict = Depends(get_current_user),
    runner: AgentRunner = Depends(_get_runner),
):
    await runner.clear_history(session_id)
    return {"status": "cleared", "session_id": session_id}