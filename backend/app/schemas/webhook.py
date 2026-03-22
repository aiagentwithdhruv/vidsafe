"""Webhook configuration schemas."""

from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class WebhookCreateRequest(BaseModel):
    url: str = Field(min_length=1)
    events: list[str] = Field(
        default_factory=lambda: ["video.decision_made", "video.reviewed"]
    )


class WebhookUpdateRequest(BaseModel):
    url: str | None = None
    events: list[str] | None = None
    status: str | None = None  # "active" or "paused"


class WebhookResponse(BaseModel):
    id: str
    url: str
    events: list[str]
    status: str
    failure_count: int
    last_delivery_at: datetime | None = None
    created_at: datetime


class WebhookListResponse(BaseModel):
    data: list[WebhookResponse]


class WebhookDelivery(BaseModel):
    id: str
    webhook_id: str
    video_id: str | None = None
    event: str
    response_status: int | None = None
    success: bool
    attempt: int
    delivered_at: datetime


class WebhookDeliveryListResponse(BaseModel):
    data: list[WebhookDelivery]
    next_cursor: str | None = None


class AlertConfigResponse(BaseModel):
    slack_webhook_url: str | None = None
    email_recipients: list[str]
    email_digest_enabled: bool
    critical_alert_categories: list[str]
    queue_threshold: int
    enabled: bool


class AlertConfigUpdateRequest(BaseModel):
    slack_webhook_url: str | None = None
    email_recipients: list[str] | None = None
    email_digest_enabled: bool | None = None
    critical_alert_categories: list[str] | None = None
    queue_threshold: int | None = Field(default=None, ge=1)
    enabled: bool | None = None
