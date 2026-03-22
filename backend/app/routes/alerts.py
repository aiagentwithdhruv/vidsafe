"""
VidSafe — Alert configuration routes.

GET   /alerts/config   Get alert configuration.
PATCH /alerts/config   Update alert config (Slack URL, email, thresholds).
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends

from app.core.security import TokenPayload, require_role
from app.schemas.common import ApiResponse
from app.schemas.webhook import AlertConfigResponse, AlertConfigUpdateRequest
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/alerts", tags=["alerts"])
logger = structlog.get_logger(__name__)

_admin_dep = require_role(["admin"])


def _get_notification_service() -> NotificationService:
    return NotificationService()


@router.get("/config", response_model=ApiResponse[AlertConfigResponse])
async def get_alert_config(
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[NotificationService, Depends(_get_notification_service)],
) -> dict:
    """Get the current alert configuration for the organization."""
    result = await service.get_alert_config(user.org_id)
    return {"data": result, "error": None, "message": "Alert config retrieved"}


@router.patch("/config", response_model=ApiResponse[AlertConfigResponse])
async def update_alert_config(
    body: AlertConfigUpdateRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[NotificationService, Depends(_get_notification_service)],
) -> dict:
    """Update alert configuration — Slack URL, email recipients, thresholds."""
    logger.info("alert_config_update", org_id=user.org_id)
    result = await service.update_alert_config(
        user.org_id, body.model_dump(exclude_unset=True)
    )
    return {"data": result, "error": None, "message": "Alert config updated"}
