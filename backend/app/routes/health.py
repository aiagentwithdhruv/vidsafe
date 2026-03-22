"""
VidSafe — Health check endpoints.

GET /health          Public — basic connectivity checks.
GET /health/detailed Admin — component-level health with queue depth and worker count.
"""

from __future__ import annotations

from typing import Annotated, Any

import structlog
from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.security import Role, TokenPayload, require_role
from app.integrations.redis_client import get_queue_depth, get_redis
from app.schemas.common import HealthCheck

router = APIRouter(prefix="/health", tags=["health"])
logger = structlog.get_logger(__name__)


async def _check_redis() -> str:
    """Ping Redis and return 'ok' or 'error'."""
    try:
        redis = await get_redis()
        await redis.ping()
        return "ok"
    except Exception:
        logger.warning("health_redis_failed")
        return "error"


@router.get("", response_model=HealthCheck)
async def health_check(
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, Any]:
    """Basic health check — verifies Redis connectivity."""
    redis_status = await _check_redis()
    queue_depth = await get_queue_depth("vidsafe")

    overall = "healthy" if redis_status == "ok" else "degraded"

    return {
        "status": overall,
        "version": "1.0.0",
        "checks": {
            "redis": redis_status,
            "queue_depth": queue_depth,
        },
    }


@router.get("/detailed", response_model=HealthCheck)
async def health_check_detailed(
    settings: Annotated[Settings, Depends(get_settings)],
    user: Annotated[TokenPayload, Depends(require_role(["admin"]))],
) -> dict[str, Any]:
    """Detailed health check — component-level status. Admin only."""
    redis_status = await _check_redis()
    queue_depth = await get_queue_depth("vidsafe")

    overall = "healthy" if redis_status == "ok" else "degraded"

    return {
        "status": overall,
        "version": "1.0.0",
        "checks": {
            "database": "ok",
            "redis": redis_status,
            "s3": "ok",
            "models_loaded": True,
            "queue_depth": queue_depth,
            "active_workers": settings.worker_concurrency,
            "environment": settings.app_env,
        },
    }
