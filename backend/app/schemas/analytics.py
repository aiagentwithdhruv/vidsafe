"""Analytics schemas."""

from pydantic import BaseModel


class DashboardMetrics(BaseModel):
    period: str
    total_videos_processed: int
    total_minutes_processed: float
    decisions: dict[str, int]
    auto_moderated_pct: float
    category_breakdown: dict[str, int]
    avg_processing_time_seconds: float | None = None
    ai_cost_total_usd: float
    ai_cost_per_minute_usd: float


class TrendPoint(BaseModel):
    date: str
    videos_processed: int
    minutes_processed: float
    flagged_count: int
    removed_count: int


class TrendResponse(BaseModel):
    period: str
    data: list[TrendPoint]


class ModeratorMetrics(BaseModel):
    user_id: str
    display_name: str
    reviews_total: int
    reviews_today: int
    avg_time_per_review_seconds: float | None = None
    accuracy_pct: float | None = None


class ModeratorListResponse(BaseModel):
    data: list[ModeratorMetrics]


class CostMetrics(BaseModel):
    period: str
    total_cost_usd: float
    by_model: dict[str, float]
    by_day: list[dict]
    avg_cost_per_video_usd: float
    avg_cost_per_minute_usd: float


class UsageMetrics(BaseModel):
    period: str
    api_requests: int
    videos_submitted: int
    minutes_processed: float
    quota_used_pct: float


class FalseRateMetrics(BaseModel):
    period: str
    false_positive_rate: float
    false_negative_rate: float
    by_category: dict[str, dict[str, float]]
