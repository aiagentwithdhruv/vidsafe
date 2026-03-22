"""Review queue schemas."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class ReviewSeverity(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class ReviewStatus(str, Enum):
    pending = "pending"
    claimed = "claimed"
    decided = "decided"


class ModeratorAction(str, Enum):
    approve = "approve"
    restrict = "restrict"
    remove = "remove"


class ReviewItem(BaseModel):
    id: str
    video_id: str
    severity: str
    categories: list[str]
    confidence: float
    status: str
    claimed_by: str | None = None
    claimed_at: datetime | None = None
    created_at: datetime


class ReviewListResponse(BaseModel):
    data: list[ReviewItem]
    next_cursor: str | None = None
    total: int | None = None


class ReviewDecisionRequest(BaseModel):
    action: ModeratorAction
    reasoning: str | None = None
    categories_override: list[str] | None = None


class BulkDecisionRequest(BaseModel):
    review_ids: list[str] = Field(max_length=50)
    action: ModeratorAction
    reasoning: str | None = None


class ReviewDecisionResponse(BaseModel):
    review_id: str
    video_id: str
    action: str
    decided_by: str
    decided_at: datetime
    webhook_delivered: bool


class ReviewStats(BaseModel):
    pending_count: int
    avg_wait_minutes: float | None = None
    by_severity: dict[str, int]
    by_category: dict[str, int]
