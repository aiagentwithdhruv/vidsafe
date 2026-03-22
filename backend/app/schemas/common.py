"""Common response envelope and shared types."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any | None = None


class ApiResponse(BaseModel, Generic[T]):
    data: T | None = None
    error: ErrorDetail | None = None
    message: str | None = None


class PaginationParams(BaseModel):
    cursor: str | None = None
    limit: int = 20


class HealthCheck(BaseModel):
    status: str
    version: str
    checks: dict[str, Any]
