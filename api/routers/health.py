"""Health check endpoints."""
from datetime import datetime
from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def health_check():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@router.get("/ready")
async def readiness():
    return {"status": "ready", "service": "LEC Intelligence OS"}