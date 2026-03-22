"""
VidSafe — Webhook configuration routes.

GET    /webhooks                  List webhook endpoints.
POST   /webhooks                  Register webhook endpoint.
PATCH  /webhooks/{id}             Update webhook.
DELETE /webhooks/{id}             Remove webhook endpoint.
GET    /webhooks/{id}/deliveries  Delivery history.
POST   /webhooks/{id}/test        Send test event to endpoint.
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query

from app.core.security import TokenPayload, require_role
from app.schemas.common import ApiResponse
from app.schemas.webhook import (
    WebhookCreateRequest,
    WebhookDeliveryListResponse,
    WebhookListResponse,
    WebhookResponse,
    WebhookUpdateRequest,
)
from app.services.webhook_service import WebhookService

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
logger = structlog.get_logger(__name__)

_admin_dep = require_role(["admin"])


def _get_webhook_service() -> WebhookService:
    return WebhookService()


@router.get("", response_model=ApiResponse[WebhookListResponse])
async def list_webhooks(
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[WebhookService, Depends(_get_webhook_service)],
) -> dict:
    """List all registered webhook endpoints."""
    result = await service.list_webhooks(user.org_id)
    return {"data": result, "error": None, "message": "Webhooks retrieved"}


@router.post("", status_code=201, response_model=ApiResponse[WebhookResponse])
async def create_webhook(
    body: WebhookCreateRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[WebhookService, Depends(_get_webhook_service)],
) -> dict:
    """Register a new webhook endpoint."""
    logger.info("webhook_create", org_id=user.org_id, url=body.url)
    result = await service.create_webhook(user.org_id, body.model_dump())
    return {"data": result, "error": None, "message": "Webhook created"}


@router.patch("/{webhook_id}", response_model=ApiResponse[WebhookResponse])
async def update_webhook(
    webhook_id: str,
    body: WebhookUpdateRequest,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[WebhookService, Depends(_get_webhook_service)],
) -> dict:
    """Update webhook URL, events, or status."""
    logger.info("webhook_update", org_id=user.org_id, webhook_id=webhook_id)
    result = await service.update_webhook(
        user.org_id, webhook_id, body.model_dump(exclude_unset=True)
    )
    return {"data": result, "error": None, "message": "Webhook updated"}


@router.delete("/{webhook_id}")
async def delete_webhook(
    webhook_id: str,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[WebhookService, Depends(_get_webhook_service)],
) -> dict:
    """Remove a webhook endpoint."""
    logger.info("webhook_delete", org_id=user.org_id, webhook_id=webhook_id)
    await service.delete_webhook(user.org_id, webhook_id)
    return {"data": None, "error": None, "message": "Webhook deleted"}


@router.get(
    "/{webhook_id}/deliveries",
    response_model=ApiResponse[WebhookDeliveryListResponse],
)
async def list_deliveries(
    webhook_id: str,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[WebhookService, Depends(_get_webhook_service)],
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    """Delivery history for a webhook endpoint."""
    result = await service.list_deliveries(
        user.org_id, webhook_id, cursor=cursor, limit=limit
    )
    return {"data": result, "error": None, "message": "Deliveries retrieved"}


@router.post("/{webhook_id}/test")
async def test_webhook(
    webhook_id: str,
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[WebhookService, Depends(_get_webhook_service)],
) -> dict:
    """Send a test event to the webhook endpoint."""
    logger.info("webhook_test", org_id=user.org_id, webhook_id=webhook_id)
    result = await service.send_test(user.org_id, webhook_id)
    return {"data": result, "error": None, "message": "Test webhook delivered"}
