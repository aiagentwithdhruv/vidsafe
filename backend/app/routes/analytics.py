"""
VidSafe — Analytics routes.

GET /analytics/dashboard    Aggregated moderation metrics.
GET /analytics/trends       Time-series trends.
GET /analytics/moderators   Per-moderator performance.
GET /analytics/costs        AI inference cost breakdown.
GET /analytics/usage        API usage stats.
GET /analytics/false-rates  False positive/negative rates.
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query

from app.core.security import ApiKeyPayload, TokenPayload, get_auth_context, require_role
from app.schemas.analytics import (
    CostMetrics,
    DashboardMetrics,
    FalseRateMetrics,
    ModeratorListResponse,
    TrendResponse,
    UsageMetrics,
)
from app.schemas.common import ApiResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])
logger = structlog.get_logger(__name__)

_admin_dep = require_role(["admin"])
_admin_lead_dep = require_role(["admin", "lead"])


def _get_analytics_service() -> AnalyticsService:
    return AnalyticsService()


@router.get("/dashboard", response_model=ApiResponse[DashboardMetrics])
async def get_dashboard(
    user: Annotated[TokenPayload, Depends(_admin_lead_dep)],
    service: Annotated[AnalyticsService, Depends(_get_analytics_service)],
    period: str = Query(default="7d", regex="^(7d|30d|90d)$"),
    category: str = Query(default="all"),
) -> dict:
    """Aggregated moderation dashboard metrics."""
    result = await service.get_dashboard(user.org_id, period=period, category=category)
    return {"data": result, "error": None, "message": "Dashboard metrics retrieved"}


@router.get("/trends", response_model=ApiResponse[TrendResponse])
async def get_trends(
    user: Annotated[TokenPayload, Depends(_admin_lead_dep)],
    service: Annotated[AnalyticsService, Depends(_get_analytics_service)],
    period: str = Query(default="7d", regex="^(7d|30d|90d)$"),
    granularity: str = Query(default="daily", regex="^(daily|weekly|monthly)$"),
) -> dict:
    """Time-series moderation trends."""
    result = await service.get_trends(
        user.org_id, period=period, granularity=granularity
    )
    return {"data": result, "error": None, "message": "Trends retrieved"}


@router.get("/moderators", response_model=ApiResponse[ModeratorListResponse])
async def get_moderator_metrics(
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[AnalyticsService, Depends(_get_analytics_service)],
    period: str = Query(default="7d", regex="^(7d|30d|90d)$"),
) -> dict:
    """Per-moderator performance metrics. Admin only."""
    result = await service.get_moderator_metrics(user.org_id, period=period)
    return {"data": result, "error": None, "message": "Moderator metrics retrieved"}


@router.get("/costs", response_model=ApiResponse[CostMetrics])
async def get_costs(
    user: Annotated[TokenPayload, Depends(_admin_dep)],
    service: Annotated[AnalyticsService, Depends(_get_analytics_service)],
    period: str = Query(default="7d", regex="^(7d|30d|90d)$"),
) -> dict:
    """AI inference cost breakdown by model and day. Admin only."""
    result = await service.get_costs(user.org_id, period=period)
    return {"data": result, "error": None, "message": "Cost metrics retrieved"}


@router.get("/usage", response_model=ApiResponse[UsageMetrics])
async def get_usage(
    auth: Annotated[TokenPayload | ApiKeyPayload, Depends(get_auth_context)],
    service: Annotated[AnalyticsService, Depends(_get_analytics_service)],
    period: str = Query(default="7d", regex="^(7d|30d|90d)$"),
) -> dict:
    """API usage statistics. Available to both JWT and API key users."""
    result = await service.get_usage(auth.org_id, period=period)
    return {"data": result, "error": None, "message": "Usage metrics retrieved"}


@router.get("/false-rates", response_model=ApiResponse[FalseRateMetrics])
async def get_false_rates(
    user: Annotated[TokenPayload, Depends(_admin_lead_dep)],
    service: Annotated[AnalyticsService, Depends(_get_analytics_service)],
    period: str = Query(default="30d", regex="^(7d|30d|90d)$"),
) -> dict:
    """False positive and false negative rates by category."""
    result = await service.get_false_rates(user.org_id, period=period)
    return {"data": result, "error": None, "message": "False rate metrics retrieved"}
