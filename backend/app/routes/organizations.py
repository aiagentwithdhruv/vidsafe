"""
VidSafe — Organization and member management routes.

GET    /organizations/me              Get current organization.
PATCH  /organizations/me              Update organization settings.
GET    /organizations/me/members      List members.
POST   /organizations/me/members      Invite a new member.
PATCH  /organizations/me/members/{id} Update member role.
DELETE /organizations/me/members/{id} Remove member.
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends

from app.core.security import TokenPayload, get_current_user, require_role
from app.schemas.common import ApiResponse
from app.schemas.organization import (
    InviteMemberRequest,
    MemberListResponse,
    MemberResponse,
    OrganizationResponse,
    OrganizationUpdateRequest,
    UpdateMemberRequest,
)
from app.services.organization_service import OrganizationService

router = APIRouter(prefix="/organizations", tags=["organizations"])
logger = structlog.get_logger(__name__)

_admin_dep = require_role(["admin"])


def _get_org_service() -> OrganizationService:
    return OrganizationService()


@router.get("/me", response_model=ApiResponse[OrganizationResponse])
async def get_my_organization(
    user: Annotated[TokenPayload, Depends(get_current_user)],
    service: Annotated[OrganizationService, Depends(_get_org_service)],
) -> dict:
    """Get the current user's organization details."""
    result = await service.get_organization(user.org_id)
    return {"data": result, "error": None, "message": "Organization retrieved"}


@router.patch("/me", response_model=ApiResponse[OrganizationResponse])
async def update_my_organization(
    body: OrganizationUpdateRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[OrganizationService, Depends(_get_org_service)],
) -> dict:
    """Update organization name or settings. Admin only."""
    logger.info("org_update", org_id=user.org_id)
    result = await service.update_organization(
        user.org_id, body.model_dump(exclude_unset=True)
    )
    return {"data": result, "error": None, "message": "Organization updated"}


@router.get("/me/members", response_model=ApiResponse[MemberListResponse])
async def list_members(
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[OrganizationService, Depends(_get_org_service)],
) -> dict:
    """List all members of the current organization. Admin only."""
    result = await service.list_members(user.org_id)
    return {"data": result, "error": None, "message": "Members retrieved"}


@router.post(
    "/me/members",
    status_code=201,
    response_model=ApiResponse[MemberResponse],
)
async def invite_member(
    body: InviteMemberRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[OrganizationService, Depends(_get_org_service)],
) -> dict:
    """Invite a new member to the organization. Admin only."""
    logger.info("member_invite", org_id=user.org_id, email=body.email, role=body.role)
    result = await service.invite_member(
        org_id=user.org_id,
        email=body.email,
        role=body.role,
        display_name=body.display_name,
    )
    return {"data": result, "error": None, "message": "Member invited"}


@router.patch(
    "/me/members/{member_id}",
    response_model=ApiResponse[MemberResponse],
)
async def update_member_role(
    member_id: str,
    body: UpdateMemberRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[OrganizationService, Depends(_get_org_service)],
) -> dict:
    """Update a member's role. Admin only."""
    logger.info(
        "member_role_update",
        org_id=user.org_id,
        member_id=member_id,
        new_role=body.role,
    )
    result = await service.update_member_role(user.org_id, member_id, body.role)
    return {"data": result, "error": None, "message": "Member role updated"}


@router.delete("/me/members/{member_id}")
async def remove_member(
    member_id: str,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[OrganizationService, Depends(_get_org_service)],
) -> dict:
    """Remove a member from the organization. Admin only."""
    logger.info("member_remove", org_id=user.org_id, member_id=member_id)
    await service.remove_member(user.org_id, member_id)
    return {"data": None, "error": None, "message": "Member removed"}
