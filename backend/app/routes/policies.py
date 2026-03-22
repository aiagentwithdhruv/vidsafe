"""
VidSafe — Policy management routes.

GET    /policies              List moderation policies.
GET    /policies/{id}         Get policy details.
POST   /policies              Create new policy version.
PATCH  /policies/{id}         Update policy (creates new version).
POST   /policies/{id}/activate   Activate a policy version.
POST   /policies/{id}/dry-run    Dry-run policy against recent videos.
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query

from app.core.security import TokenPayload, require_role
from app.schemas.common import ApiResponse
from app.schemas.policy import (
    DryRunRequest,
    DryRunResult,
    PolicyCreateRequest,
    PolicyListResponse,
    PolicyResponse,
    PolicyUpdateRequest,
)
from app.services.policy_service import PolicyService

router = APIRouter(prefix="/policies", tags=["policies"])
logger = structlog.get_logger(__name__)

_admin_dep = require_role(["admin"])


def _get_policy_service() -> PolicyService:
    return PolicyService()


@router.get("", response_model=ApiResponse[PolicyListResponse])
async def list_policies(
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[PolicyService, Depends(_get_policy_service)],
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    """List all moderation policies (active + historical)."""
    result = await service.list_policies(user.org_id, cursor=cursor, limit=limit)
    return {"data": result, "error": None, "message": "Policies retrieved"}


@router.get("/{policy_id}", response_model=ApiResponse[PolicyResponse])
async def get_policy(
    policy_id: str,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[PolicyService, Depends(_get_policy_service)],
) -> dict:
    """Get policy details including thresholds, keywords, and rules."""
    result = await service.get_policy(user.org_id, policy_id)
    return {"data": result, "error": None, "message": "Policy retrieved"}


@router.post("", status_code=201, response_model=ApiResponse[PolicyResponse])
async def create_policy(
    body: PolicyCreateRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[PolicyService, Depends(_get_policy_service)],
) -> dict:
    """Create a new moderation policy version."""
    logger.info("policy_create", org_id=user.org_id, name=body.name)
    result = await service.create_policy(user.org_id, body.model_dump())
    return {"data": result, "error": None, "message": "Policy created"}


@router.patch("/{policy_id}", response_model=ApiResponse[PolicyResponse])
async def update_policy(
    policy_id: str,
    body: PolicyUpdateRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[PolicyService, Depends(_get_policy_service)],
) -> dict:
    """Update a policy. Creates a new version if the policy is active."""
    logger.info("policy_update", org_id=user.org_id, policy_id=policy_id)
    result = await service.update_policy(
        user.org_id, policy_id, body.model_dump(exclude_unset=True)
    )
    return {"data": result, "error": None, "message": "Policy updated"}


@router.post(
    "/{policy_id}/activate",
    response_model=ApiResponse[PolicyResponse],
)
async def activate_policy(
    policy_id: str,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[PolicyService, Depends(_get_policy_service)],
) -> dict:
    """Activate a policy version. Deactivates the currently active policy."""
    logger.info("policy_activate", org_id=user.org_id, policy_id=policy_id)
    result = await service.activate_policy(user.org_id, policy_id)
    return {"data": result, "error": None, "message": "Policy activated"}


@router.post(
    "/{policy_id}/dry-run",
    response_model=ApiResponse[DryRunResult],
)
async def dry_run_policy(
    policy_id: str,
    body: DryRunRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[PolicyService, Depends(_get_policy_service)],
) -> dict:
    """Dry-run a policy against the most recent N videos to preview impact."""
    logger.info(
        "policy_dry_run",
        org_id=user.org_id,
        policy_id=policy_id,
        video_count=body.video_count,
    )
    result = await service.dry_run(user.org_id, policy_id, body.video_count)
    return {"data": result, "error": None, "message": "Dry run completed"}
