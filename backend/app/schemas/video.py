"""Video request/response schemas."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, HttpUrl


class VideoSourceType(str, Enum):
    upload = "upload"
    url = "url"
    s3 = "s3"


class VideoPriority(str, Enum):
    normal = "normal"
    high = "high"


class VideoStatus(str, Enum):
    pending = "pending"
    ingesting = "ingesting"
    extracting = "extracting"
    analyzing_visual = "analyzing_visual"
    analyzing_audio = "analyzing_audio"
    fusing = "fusing"
    decided = "decided"
    failed = "failed"
    cancelled = "cancelled"


class AnalysisConfig(BaseModel):
    frame_rate: int = Field(default=5, ge=1, le=30)
    enable_ocr: bool = True
    enable_face_detection: bool = True
    enable_audio: bool = True


class VideoSubmitRequest(BaseModel):
    source_type: VideoSourceType
    url: str | None = None
    s3_bucket: str | None = None
    s3_key: str | None = None
    callback_url: str | None = None
    priority: VideoPriority = VideoPriority.normal
    metadata: dict | None = None
    analysis_config: AnalysisConfig | None = None


class DecisionSummary(BaseModel):
    action: str
    confidence: float
    categories: list[str]
    auto_moderated: bool


class VideoResponse(BaseModel):
    id: str
    organization_id: str
    source_type: str
    source_url: str | None = None
    status: str
    duration_seconds: float | None = None
    frame_count_extracted: int | None = None
    priority: str
    decision: DecisionSummary | None = None
    metadata: dict | None = None
    error_message: str | None = None
    processing_started_at: datetime | None = None
    processing_completed_at: datetime | None = None
    created_at: datetime


class VideoSubmitResponse(BaseModel):
    id: str
    status: str
    created_at: datetime
    estimated_completion_seconds: int | None = None
    status_url: str
    callback_url: str | None = None


class VideoStatusResponse(BaseModel):
    id: str
    status: str
    progress_pct: int | None = None
    current_stage: str | None = None


class VideoListResponse(BaseModel):
    data: list[VideoResponse]
    next_cursor: str | None = None
    total: int | None = None
