"""
LEC Intelligence OS — FastAPI entry point.

This module initializes the FastAPI application, configures middleware
(CORS, logging), registers routers, and sets up lifecycle hooks.

Middleware Stack:
    - CORS: Enables cross-origin requests from frontend
    - Logging: Request/response timing and error logging
    - Exception Handling: Global error handler for unhandled exceptions
"""
from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from api.routers import agent, health, auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("LEC Intelligence OS starting...")
    yield
    logger.info("LEC Intelligence OS shutting down.")


app = FastAPI(
    title="LEC Intelligence OS",
    version="1.0.0",
    description="AI-powered intelligence platform for LEC global operations.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3001", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_origin_regex=".*",
    expose_headers=["X-Response-Time-Ms", "Content-Type"],
)


@app.middleware("http")
async def request_timing(request: Request, call_next):
    start = time.monotonic()
    response = await call_next(request)
    latency = (time.monotonic() - start) * 1000
    response.headers["X-Response-Time-Ms"] = f"{latency:.1f}"
    logger.info(f"{request.method} {request.url.path} -> {response.status_code} ({latency:.0f}ms)")
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)},
    )


app.include_router(health.router, prefix="/health", tags=["Health"])
app.include_router(auth.router, prefix="/auth", tags=["Auth"])
app.include_router(agent.router, prefix="/agent", tags=["Agent"])