"""
VidSafe — Moderation results routes.

GET /videos/{id}/results           Full moderation results (visual + audio + fusion).
GET /videos/{id}/results/visual    Visual analysis results only.
GET /videos/{id}/results/audio     Audio analysis results only.
GET /videos/{id}/results/evidence  Evidence artifacts (flagged frames, transcript segments).
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends

from app.core.security import ApiKeyPayload, TokenPayload, get_auth_context
from app.schemas.common import ApiResponse
from app.schemas.result import (
    AudioResults,
    EvidenceResponse,
    FullResults,
    VisualResults,
)
from app.services.result_service import ResultService

router = APIRouter(prefix="/videos", tags=["results"])
logger = structlog.get_logger(__name__)


def _get_result_service() -> ResultService:
    return ResultService()


def _org_id(auth: TokenPayload | ApiKeyPayload) -> str:
    return auth.org_id


@router.get(
    "/{video_id}/results",
    response_model=ApiResponse[FullResults],
)
async def get_full_results(
    video_id: str,
    auth: Annotated[TokenPayload | ApiKeyPayload, Depends(get_auth_context)],
    service: Annotated[ResultService, Depends(_get_result_service)],
) -> dict:
    """Full moderation results including visual, audio, and fusion decision."""
    result = await service.get_full_results(_org_id(auth), video_id)
    return {"data": result, "error": None, "message": "Results retrieved"}


@router.get(
    "/{video_id}/results/visual",
    response_model=ApiResponse[VisualResults],
)
async def get_visual_results(
    video_id: str,
    auth: Annotated[TokenPayload | ApiKeyPayload, Depends(get_auth_context)],
    service: Annotated[ResultService, Depends(_get_result_service)],
) -> dict:
    """Visual analysis results — per-frame detections, NSFW score, faces, OCR."""
    result = await service.get_visual_results(_org_id(auth), video_id)
    return {"data": result, "error": None, "message": "Visual results retrieved"}


@router.get(
    "/{video_id}/results/audio",
    response_model=ApiResponse[AudioResults],
)
async def get_audio_results(
    video_id: str,
    auth: Annotated[TokenPayload | ApiKeyPayload, Depends(get_auth_context)],
    service: Annotated[ResultService, Depends(_get_result_service)],
) -> dict:
    """Audio analysis results — transcript, toxicity segments, profanity."""
    result = await service.get_audio_results(_org_id(auth), video_id)
    return {"data": result, "error": None, "message": "Audio results retrieved"}


@router.get(
    "/{video_id}/results/evidence",
    response_model=ApiResponse[EvidenceResponse],
)
async def get_evidence(
    video_id: str,
    auth: Annotated[TokenPayload | ApiKeyPayload, Depends(get_auth_context)],
    service: Annotated[ResultService, Depends(_get_result_service)],
) -> dict:
    """Evidence artifacts — flagged frames and transcript segments for review."""
    result = await service.get_evidence(_org_id(auth), video_id)
    return {"data": result, "error": None, "message": "Evidence retrieved"}
