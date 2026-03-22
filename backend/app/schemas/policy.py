"""Policy management schemas."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class PolicyStatus(str, Enum):
    draft = "draft"
    active = "active"
    archived = "archived"


class PolicyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    thresholds: dict[str, float] = Field(
        default_factory=lambda: {
            "nudity": 0.80,
            "violence": 0.60,
            "hate_speech": 0.70,
            "spam": 0.90,
            "self_harm": 0.50,
            "weapons": 0.70,
        }
    )
    auto_moderate_confidence: float = Field(default=0.95, ge=0.5, le=1.0)
    keyword_blocklist: list[str] = Field(default_factory=list)
    keyword_allowlist: list[str] = Field(default_factory=list)
    enabled_categories: list[str] = Field(
        default_factory=lambda: [
            "nudity", "violence", "hate_speech", "spam", "self_harm", "weapons"
        ]
    )


class PolicyUpdateRequest(BaseModel):
    name: str | None = None
    thresholds: dict[str, float] | None = None
    auto_moderate_confidence: float | None = Field(default=None, ge=0.5, le=1.0)
    keyword_blocklist: list[str] | None = None
    keyword_allowlist: list[str] | None = None
    enabled_categories: list[str] | None = None


class PolicyResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    version: int
    status: str
    thresholds: dict[str, float]
    auto_moderate_confidence: float
    keyword_blocklist: list[str]
    keyword_allowlist: list[str]
    enabled_categories: list[str]
    created_at: datetime
    activated_at: datetime | None = None


class PolicyListResponse(BaseModel):
    data: list[PolicyResponse]
    next_cursor: str | None = None


class DryRunRequest(BaseModel):
    video_count: int = Field(default=100, ge=1, le=1000)


class DryRunResult(BaseModel):
    videos_tested: int
    would_approve: int
    would_flag: int
    would_restrict: int
    would_remove: int
    changes_from_current: int
