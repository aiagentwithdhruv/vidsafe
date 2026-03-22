"""
VidSafe — Authentication routes.

POST /auth/login   Public — email + password login, returns JWT.
POST /auth/signup  Public — create account + organization.
POST /auth/refresh Public — refresh an expired access token.
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    SignupRequest,
    TokenResponse,
    UserResponse,
)
from app.schemas.common import ApiResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])
logger = structlog.get_logger(__name__)


def _get_auth_service() -> AuthService:
    return AuthService()


@router.post("/login", response_model=ApiResponse[TokenResponse])
async def login(
    body: LoginRequest,
    service: Annotated[AuthService, Depends(_get_auth_service)],
) -> dict:
    """Authenticate with email and password. Returns JWT tokens."""
    logger.info("auth_login_attempt", email=body.email)
    result = await service.login(body.email, body.password)
    return {"data": result, "error": None, "message": "Login successful"}


@router.post("/signup", status_code=201, response_model=ApiResponse[UserResponse])
async def signup(
    body: SignupRequest,
    service: Annotated[AuthService, Depends(_get_auth_service)],
) -> dict:
    """Create a new user account and organization."""
    logger.info("auth_signup_attempt", email=body.email)
    result = await service.signup(
        email=body.email,
        password=body.password,
        display_name=body.display_name,
        organization_name=body.organization_name,
    )
    return {"data": result, "error": None, "message": "Account created successfully"}


@router.post("/refresh", response_model=ApiResponse[TokenResponse])
async def refresh_token(
    body: RefreshRequest,
    service: Annotated[AuthService, Depends(_get_auth_service)],
) -> dict:
    """Refresh an expired access token using a refresh token."""
    result = await service.refresh(body.refresh_token)
    return {"data": result, "error": None, "message": "Token refreshed"}
