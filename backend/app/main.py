"""
VidSafe — FastAPI application entry point.

Creates the app instance, registers middleware, exception handlers,
and all route modules under /api/v1.
"""

from __future__ import annotations

import structlog
from fastapi import FastAPI

from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import register_middleware
from app.routes import (
    alerts,
    analytics,
    api_keys,
    auth,
    health,
    organizations,
    policies,
    results,
    reviews,
    videos,
    webhooks,
)

logger = structlog.get_logger(__name__)

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    """Build and configure the VidSafe FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="VidSafe API",
        description="AI Video Intelligence & Content Moderation Platform",
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # ── Middleware ─────────────────────────────────────────────────
    register_middleware(app)

    # ── Exception handlers ────────────────────────────────────────
    register_exception_handlers(app)

    # ── Routes ────────────────────────────────────────────────────
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(videos.router, prefix=API_PREFIX)
    app.include_router(results.router, prefix=API_PREFIX)
    app.include_router(reviews.router, prefix=API_PREFIX)
    app.include_router(policies.router, prefix=API_PREFIX)
    app.include_router(analytics.router, prefix=API_PREFIX)
    app.include_router(organizations.router, prefix=API_PREFIX)
    app.include_router(api_keys.router, prefix=API_PREFIX)
    app.include_router(webhooks.router, prefix=API_PREFIX)
    app.include_router(alerts.router, prefix=API_PREFIX)

    logger.info(
        "app_created",
        env=settings.app_env,
        routes=len(app.routes),
    )

    return app


app = create_app()
