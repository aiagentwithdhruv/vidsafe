"""
VidSafe — Middleware stack.

- CORS (configured from Settings)
- Request logging with unique request_id
- Tenant context extraction from JWT / API key
"""

from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from app.core.config import Settings, get_settings

logger = logging.getLogger("vidsafe.middleware")


# ── CORS Setup ───────────────────────────────────────────────────────


def add_cors_middleware(app: FastAPI, settings: Settings | None = None) -> None:
    """Attach CORS middleware configured from application settings."""
    _settings = settings or get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )


# ── Request Logging Middleware ───────────────────────────────────────


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log every request with method, path, status, duration, and a unique request_id.

    The ``X-Request-ID`` response header is set so callers can correlate
    logs with their requests.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id

        start = time.perf_counter()
        response: Response | None = None
        try:
            response = await call_next(request)
            return response
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            status = response.status_code if response else 500
            org_id = getattr(request.state, "org_id", None)

            log_data = {
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": status,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else None,
                "org_id": org_id,
            }

            if status >= 500:
                logger.error("request completed", extra=log_data)
            elif status >= 400:
                logger.warning("request completed", extra=log_data)
            else:
                logger.info("request completed", extra=log_data)

            if response is not None:
                response.headers["X-Request-ID"] = request_id


# ── Tenant Context Middleware ────────────────────────────────────────


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Extract organization context from the JWT or API key and set it
    on ``request.state`` so downstream handlers and logging can access
    the tenant without re-parsing auth.

    This is a *best-effort* extraction. Routes that require auth will
    still enforce it via FastAPI dependencies. The middleware simply
    populates ``request.state.org_id`` and ``request.state.user_id``
    early for logging and tenant-scoped DB queries.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Initialize state defaults so downstream code can always access them
        request.state.org_id = None
        request.state.user_id = None

        # Try JWT extraction (lightweight — no DB call)
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header.split(" ", 1)[1]
            self._extract_from_jwt(request, token)
        elif api_key := request.headers.get("x-api-key"):
            # For API key, we just mark that there IS an API key present.
            # Full validation happens in the security dependency (needs DB).
            request.state.auth_method = "api_key"

        return await call_next(request)

    @staticmethod
    def _extract_from_jwt(request: Request, token: str) -> None:
        """Best-effort JWT decode to populate request state.

        Does NOT raise on failure — auth enforcement happens in dependencies.
        """
        import jwt as pyjwt

        settings = get_settings()
        try:
            claims = pyjwt.decode(
                token,
                settings.jwt_secret,
                algorithms=[settings.jwt_algorithm],
                options={"verify_exp": False},  # middleware is informational
            )
            request.state.user_id = claims.get("sub")
            app_metadata = claims.get("app_metadata", {})
            request.state.org_id = app_metadata.get(
                "org_id", claims.get("org_id")
            )
            request.state.auth_method = "jwt"
        except Exception:
            # Silently ignore — auth dependency will handle invalid tokens
            pass


# ── Middleware Registration ──────────────────────────────────────────


def register_middleware(app: FastAPI) -> None:
    """Wire all middleware onto the FastAPI app in the correct order.

    Middleware executes in *reverse* registration order, so the last
    registered middleware runs first on the request path.

    Order on the REQUEST path (top = first to run):
        1. TenantContextMiddleware  (sets org_id early)
        2. RequestLoggingMiddleware (logs with org_id context)
        3. CORS                     (handles preflight)
    """
    # CORS is added first (runs last on request, first on response)
    add_cors_middleware(app)

    # Logging wraps around the actual handler
    app.add_middleware(RequestLoggingMiddleware)

    # Tenant context is outermost — runs first on request
    app.add_middleware(TenantContextMiddleware)
