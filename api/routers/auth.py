"""JWT Authentication Router.

Provides endpoints for user authentication and token generation.
Uses HS256 symmetric signing for JWT tokens.

Endpoints:
    POST /login: Authenticate user and return JWT token

Demo Users (for development):
    - admin / lec2024
    - analyst / analyst123

Security Notes:
    - Change JWT_SECRET in production
    - Tokens expire after ACCESS_TOKEN_EXPIRE_MINUTES
    - Use HTTPS in production
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta

import jwt
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

router = APIRouter()

SECRET_KEY = os.environ.get("JWT_SECRET", "lec-dev-secret-change-in-prod")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

DEMO_USERS = {
    "admin": "lec2024",
    "analyst": "analyst123",
}


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = ACCESS_TOKEN_EXPIRE_MINUTES * 60


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest):
    if DEMO_USERS.get(req.username) != req.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    payload = {
        "sub": req.username,
        "exp": datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        "iat": datetime.utcnow(),
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return TokenResponse(access_token=token)