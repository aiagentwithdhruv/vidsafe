"""
VidSafe — API key management routes.

GET    /api-keys        List API keys (masked).
POST   /api-keys        Create API key (returns raw key once).
PATCH  /api-keys/{id}   Update API key (name, rate limit, status).
DELETE /api-keys/{id}   Revoke API key.
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends

from app.core.security import TokenPayload, require_role
from app.schemas.common import ApiResponse
from app.schemas.organization import (
    ApiKeyCreateRequest,
    ApiKeyCreatedResponse,
    ApiKeyResponse,
)
from app.services.api_key_service import ApiKeyService

router = APIRouter(prefix="/api-keys", tags=["api-keys"])
logger = structlog.get_logger(__name__)

_admin_dep = require_role(["admin"])


def _get_api_key_service() -> ApiKeyService:
    return ApiKeyService()


@router.get("", response_model=ApiResponse[list[ApiKeyResponse]])
async def list_api_keys(
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[ApiKeyService, Depends(_get_api_key_service)],
) -> dict:
    """List all API keys for the organization (keys are masked)."""
    result = await service.list_keys(user.org_id)
    return {"data": result, "error": None, "message": "API keys retrieved"}


@router.post("", status_code=201, response_model=ApiResponse[ApiKeyCreatedResponse])
async def create_api_key(
    body: ApiKeyCreateRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[ApiKeyService, Depends(_get_api_key_service)],
) -> dict:
    """Create a new API key. The raw key is returned only once."""
    logger.info("api_key_create", org_id=user.org_id, name=body.name)
    result = await service.create_key(user.org_id, body.model_dump())
    return {
        "data": result,
        "error": None,
        "message": "Store this key securely. It will not be shown again.",
    }


@router.patch("/{key_id}", response_model=ApiResponse[ApiKeyResponse])
async def update_api_key(
    key_id: str,
    body: ApiKeyCreateRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[ApiKeyService, Depends(_get_api_key_service)],
) -> dict:
    """Update API key name, rate limit, or status."""
    logger.info("api_key_update", org_id=user.org_id, key_id=key_id)
    result = await service.update_key(
        user.org_id, key_id, body.model_dump(exclude_unset=True)
    )
    return {"data": result, "error": None, "message": "API key updated"}


@router.delete("/{key_id}")
async def revoke_api_key(
    key_id: str,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[ApiKeyService, Depends(_get_api_key_service)],
) -> dict:
    """Revoke an API key. This action cannot be undone."""
    logger.info("api_key_revoke", org_id=user.org_id, key_id=key_id)
    await service.revoke_key(user.org_id, key_id)
    return {"data": None, "error": None, "message": "API key revoked"}
