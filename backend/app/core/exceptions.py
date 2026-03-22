"""
VidSafe — Centralized exception hierarchy and error handlers.

All API errors return a consistent envelope:
    {
        "data": null,
        "error": {
            "code": "NOT_FOUND",
            "message": "Video not found.",
            "details": { ... }  // optional
        }
    }
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("vidsafe.exceptions")


# ── Base Exception ───────────────────────────────────────────────────


class AppError(Exception):
    """Base application error — all domain errors inherit from this."""

    def __init__(
        self,
        *,
        code: str = "INTERNAL_ERROR",
        message: str = "An unexpected error occurred.",
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


# ── Specific Errors ──────────────────────────────────────────────────


class NotFoundError(AppError):
    def __init__(
        self,
        message: str = "Resource not found.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="NOT_FOUND",
            message=message,
            status_code=404,
            details=details,
        )


class UnauthorizedError(AppError):
    def __init__(
        self,
        message: str = "Authentication required.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="UNAUTHORIZED",
            message=message,
            status_code=401,
            details=details,
        )


class ForbiddenError(AppError):
    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="FORBIDDEN",
            message=message,
            status_code=403,
            details=details,
        )


class ValidationError(AppError):
    def __init__(
        self,
        message: str = "Validation failed.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="VALIDATION_ERROR",
            message=message,
            status_code=422,
            details=details,
        )


class RateLimitError(AppError):
    def __init__(
        self,
        message: str = "Rate limit exceeded. Try again later.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="RATE_LIMIT_EXCEEDED",
            message=message,
            status_code=429,
            details=details,
        )


class QuotaExceededError(AppError):
    def __init__(
        self,
        message: str = "Usage quota exceeded for this billing period.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="QUOTA_EXCEEDED",
            message=message,
            status_code=429,
            details=details,
        )


class ProcessingError(AppError):
    def __init__(
        self,
        message: str = "An error occurred while processing the request.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="PROCESSING_ERROR",
            message=message,
            status_code=500,
            details=details,
        )


class DuplicateError(AppError):
    def __init__(
        self,
        message: str = "Resource already exists.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="DUPLICATE",
            message=message,
            status_code=409,
            details=details,
        )


# ── Error Response Builder ──────────────────────────────────────────


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "data": None,
            "error": {
                "code": code,
                "message": message,
                "details": details or {},
            },
        },
    )


# ── Handler Registration ────────────────────────────────────────────


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all exception handlers to the FastAPI app instance."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.error(
                "AppError %s: %s | details=%s",
                exc.code,
                exc.message,
                exc.details,
            )
        return _error_response(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = []
        for err in exc.errors():
            field = " -> ".join(str(loc) for loc in err.get("loc", []))
            errors.append({"field": field, "message": err.get("msg", "")})
        return _error_response(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Request validation failed.",
            details={"errors": errors},
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code_map: dict[int, str] = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            429: "RATE_LIMIT_EXCEEDED",
        }
        return _error_response(
            status_code=exc.status_code,
            code=code_map.get(exc.status_code, "HTTP_ERROR"),
            message=str(exc.detail) if exc.detail else "An error occurred.",
        )

    @app.exception_handler(Exception)
    async def handle_unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s", exc)
        return _error_response(
            status_code=500,
            code="INTERNAL_ERROR",
            message="An unexpected error occurred.",
        )
