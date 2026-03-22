"""
VidSafe — Video ingestion and status routes.

POST   /videos           Submit video for moderation (file upload or URL).
GET    /videos           List videos with filters and pagination.
GET    /videos/{id}      Get video details.
GET    /videos/{id}/status  Lightweight status check.
DELETE /videos/{id}      Cancel processing or soft-delete.
"""

from __future__ import annotations

from typing import Annotated, Any

import structlog
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from app.core.security import (
    ApiKeyPayload,
    Role,
    TokenPayload,
    get_auth_context,
    require_role,
)
from app.schemas.common import ApiResponse
from app.schemas.video import (
    VideoListResponse,
    VideoResponse,
    VideoStatusResponse,
    VideoSubmitRequest,
    VideoSubmitResponse,
)
from app.services.video_service import VideoService

router = APIRouter(prefix="/videos", tags=["videos"])
logger = structlog.get_logger(__name__)


def _get_video_service() -> VideoService:
    return VideoService()


def _org_id_from_auth(auth: TokenPayload | ApiKeyPayload) -> str:
    """Extract organization_id from either JWT or API key payload."""
    return auth.org_id


@router.post("", status_code=202, response_model=ApiResponse[VideoSubmitResponse])
async def submit_video(
    body: VideoSubmitRequest,
    auth: Annotated[TokenPayload | ApiKeyPayload, Depends(get_auth_context)],
    service: Annotated[VideoService, Depends(_get_video_service)],
) -> dict:
    """Submit a video for moderation via URL or S3 reference.

    Returns 202 Accepted with a status URL for polling.
    """
    org_id = _org_id_from_auth(auth)
    logger.info(
        "video_submit",
        org_id=org_id,
        source_type=body.source_type,
        priority=body.priority,
    )
    result = await service.submit_video(org_id, body.model_dump())
    return {"data": result, "error": None, "message": "Video submitted for processing"}


@router.post(
    "/upload",
    status_code=202,
    response_model=ApiResponse[VideoSubmitResponse],
)
async def upload_video(
    file: UploadFile = File(...),
    callback_url: str | None = Form(default=None),
    priority: str = Form(default="normal"),
    metadata: str | None = Form(default=None),
    auth: TokenPayload | ApiKeyPayload = Depends(get_auth_context),
    service: VideoService = Depends(_get_video_service),
) -> dict:
    """Submit a video via multipart file upload."""
    import json as _json

    org_id = _org_id_from_auth(auth)
    parsed_meta = _json.loads(metadata) if metadata else None

    logger.info("video_upload", org_id=org_id, filename=file.filename)
    result = await service.submit_upload(
        org_id=org_id,
        file=file,
        callback_url=callback_url,
        priority=priority,
        metadata=parsed_meta,
    )
    return {"data": result, "error": None, "message": "Video uploaded for processing"}


@router.get("", response_model=ApiResponse[VideoListResponse])
async def list_videos(
    auth: Annotated[TokenPayload | ApiKeyPayload, Depends(get_auth_context)],
    service: Annotated[VideoService, Depends(_get_video_service)],
    status: str | None = Query(default=None, description="Filter by status"),
    decision: str | None = Query(default=None, description="Filter by decision action"),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    """List videos for the authenticated organization."""
    org_id = _org_id_from_auth(auth)
    result = await service.list_videos(
        org_id=org_id,
        status=status,
        decision=decision,
        cursor=cursor,
        limit=limit,
    )
    return {"data": result, "error": None, "message": "Videos retrieved"}


@router.get("/{video_id}", response_model=ApiResponse[VideoResponse])
async def get_video(
    video_id: str,
    auth: Annotated[TokenPayload | ApiKeyPayload, Depends(get_auth_context)],
    service: Annotated[VideoService, Depends(_get_video_service)],
) -> dict:
    """Get full details for a single video."""
    org_id = _org_id_from_auth(auth)
    result = await service.get_video(org_id, video_id)
    return {"data": result, "error": None, "message": "Video retrieved"}


@router.get("/{video_id}/status", response_model=ApiResponse[VideoStatusResponse])
async def get_video_status(
    video_id: str,
    auth: Annotated[TokenPayload | ApiKeyPayload, Depends(get_auth_context)],
    service: Annotated[VideoService, Depends(_get_video_service)],
) -> dict:
    """Lightweight status check for a video."""
    org_id = _org_id_from_auth(auth)
    result = await service.get_video_status(org_id, video_id)
    return {"data": result, "error": None, "message": "Status retrieved"}


@router.delete(
    "/{video_id}",
    dependencies=[Depends(require_role(["admin"]))],
)
async def delete_video(
    video_id: str,
    auth: Annotated[TokenPayload, Depends(require_role(["admin"]))],
    service: Annotated[VideoService, Depends(_get_video_service)],
) -> dict:
    """Cancel processing or soft-delete a video record. Admin only."""
    logger.info("video_delete", org_id=auth.org_id, video_id=video_id)
    await service.delete_video(auth.org_id, video_id)
    return {"data": None, "error": None, "message": "Video deleted"}
