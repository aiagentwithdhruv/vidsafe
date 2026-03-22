"""Moderation result schemas."""

from datetime import datetime

from pydantic import BaseModel


class Detection(BaseModel):
    frame_index: int
    timestamp_ms: int
    label: str
    confidence: float
    bbox: list[float]
    category: str | None = None


class VisualResults(BaseModel):
    object_detections: list[Detection]
    nsfw_score: float
    face_count_max: int
    ocr_text: list[str]
    scene_categories: list[str] | None = None


class ToxicitySegment(BaseModel):
    start_ms: int
    end_ms: int
    text: str
    toxicity_score: float
    categories: list[str]


class AudioResults(BaseModel):
    transcript: str
    language: str
    toxicity_segments: list[ToxicitySegment]
    overall_toxicity: float
    profanity_count: int


class DecisionDetail(BaseModel):
    action: str
    confidence: float
    reasoning: str
    categories: list[str]
    auto_moderated: bool


class FullResults(BaseModel):
    video_id: str
    decision: DecisionDetail
    visual: VisualResults
    audio: AudioResults
    policy_version: str | None = None
    processed_at: datetime


class EvidenceItem(BaseModel):
    type: str  # "frame" or "audio_segment"
    timestamp_ms: int
    url: str | None = None
    description: str
    confidence: float
    category: str


class EvidenceResponse(BaseModel):
    video_id: str
    items: list[EvidenceItem]
