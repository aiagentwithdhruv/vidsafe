"""Video ingestion and lifecycle management service.

Handles video submission, status tracking, listing, and cancellation.
Delegates DB access to repositories and async processing to Redis queue.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ProcessingError, ValidationError
from app.integrations.redis_client import enqueue_job
from app.repositories.decision_repo import DecisionRepo
from app.repositories.video_repo import VideoRepo

logger = structlog.get_logger(__name__)

# Statuses that allow cancellation
_CANCELLABLE_STATUSES = frozenset({
    "pending", "ingesting", "extracting",
    "analyzing_visual", "analyzing_audio", "fusing",
})


class VideoService:
    """Business logic for video ingestion, status, and lifecycle."""

    def __init__(
        self,
        video_repo: VideoRepo | None = None,
        decision_repo: DecisionRepo | None = None,
    ) -> None:
        self._video_repo = video_repo or VideoRepo()
        self._decision_repo = decision_repo or DecisionRepo()

    # ------------------------------------------------------------------
    # Submit
    # ------------------------------------------------------------------

    async def submit_video(
        self,
        org_id: str,
        data: dict,
    ) -> dict:
        """Create a video record and enqueue an ingestion job.

        Parameters
        ----------
        org_id:
            The tenant organization ID.
        data:
            Validated request payload (source_type, url, priority, etc.).

        Returns
        -------
        dict with video record including ``id``, ``status``, ``created_at``.
        """
        settings = get_settings()
        log = logger.bind(org_id=org_id)

        record_data = {
            "source_type": data["source_type"],
            "source_url": data.get("url"),
            "s3_key": data.get("s3_key"),
            "callback_url": data.get("callback_url"),
            "priority": data.get("priority", "normal"),
            "metadata": data.get("metadata"),
            "frame_rate_analyzed": (
                data.get("analysis_config", {}).get("frame_rate", settings.frame_extraction_fps)
                if data.get("analysis_config")
                else settings.frame_extraction_fps
            ),
            "status": "pending",
            "processing_started_at": datetime.now(timezone.utc).isoformat(),
        }

        video = await self._video_repo.create(org_id, record_data)
        if not video:
            log.error("video_creation_returned_none")
            raise ProcessingError(message="Failed to create video record.")

        video_id = video["id"]
        log = log.bind(video_id=video_id)

        try:
            job_id = await enqueue_job(
                queue_name="ingestion",
                job_type="ingest",
                data={
                    "video_id": video_id,
                    "organization_id": org_id,
                    "source_type": record_data["source_type"],
                    "source_url": record_data.get("source_url"),
                    "s3_key": record_data.get("s3_key"),
                    "priority": record_data["priority"],
                    "analysis_config": data.get("analysis_config"),
                },
            )
            log.info("ingestion_job_enqueued", job_id=job_id)
        except Exception:
            log.exception("ingestion_job_enqueue_failed")
            await self._video_repo.update_status(
                org_id, video_id, "failed", error_message="Failed to enqueue ingestion job."
            )
            raise ProcessingError(message="Failed to enqueue video for processing.")

        status_url = f"{settings.api_base_url}/api/v1/videos/{video_id}/status"

        return {
            **video,
            "status_url": status_url,
            "job_id": job_id,
        }

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_video(self, org_id: str, video_id: str) -> dict:
        """Fetch a single video with its decision (if any).

        Raises
        ------
        NotFoundError
            If the video does not exist for this organization.
        """
        video = await self._video_repo.get_by_id(org_id, video_id)
        if not video:
            raise NotFoundError(
                message="Video not found.",
                details={"video_id": video_id},
            )

        decision = await self._decision_repo.get_by_video_id(org_id, video_id)
        if decision:
            video["decision"] = {
                "action": decision["action"],
                "confidence": decision["confidence"],
                "categories": decision.get("categories", []),
                "auto_moderated": decision.get("auto_moderated", False),
            }

        return video

    async def list_videos(
        self,
        org_id: str,
        *,
        status: str | None = None,
        priority: str | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> dict:
        """Return a paginated list of videos for the organization.

        Returns
        -------
        dict with ``data`` (list), ``next_cursor``, and ``total``.
        """
        if limit < 1 or limit > 100:
            raise ValidationError(
                message="Limit must be between 1 and 100.",
                details={"limit": limit},
            )

        rows, next_cursor = await self._video_repo.list(
            org_id,
            status=status,
            priority=priority,
            cursor=cursor,
            limit=limit,
        )

        return {
            "data": rows,
            "next_cursor": next_cursor,
            "total": len(rows),
        }

    async def get_video_status(self, org_id: str, video_id: str) -> dict:
        """Return lightweight status information for a video.

        Raises
        ------
        NotFoundError
            If the video does not exist for this organization.
        """
        video = await self._video_repo.get_by_id(org_id, video_id)
        if not video:
            raise NotFoundError(
                message="Video not found.",
                details={"video_id": video_id},
            )

        progress_map: dict[str, int] = {
            "pending": 0,
            "ingesting": 10,
            "extracting": 25,
            "analyzing_visual": 45,
            "analyzing_audio": 65,
            "fusing": 85,
            "decided": 100,
            "failed": 100,
            "cancelled": 100,
        }

        return {
            "id": video["id"],
            "status": video["status"],
            "progress_pct": progress_map.get(video["status"], 0),
            "current_stage": video["status"],
        }

    # ------------------------------------------------------------------
    # Cancel
    # ------------------------------------------------------------------

    async def cancel_video(self, org_id: str, video_id: str) -> dict:
        """Cancel processing for a video that has not yet completed.

        Raises
        ------
        NotFoundError
            If the video does not exist.
        ValidationError
            If the video is not in a cancellable state.
        """
        video = await self._video_repo.get_by_id(org_id, video_id)
        if not video:
            raise NotFoundError(
                message="Video not found.",
                details={"video_id": video_id},
            )

        current_status = video["status"]
        if current_status not in _CANCELLABLE_STATUSES:
            raise ValidationError(
                message=f"Cannot cancel video in '{current_status}' status.",
                details={"video_id": video_id, "current_status": current_status},
            )

        updated = await self._video_repo.update_status(
            org_id, video_id, "cancelled"
        )
        logger.info("video_cancelled", org_id=org_id, video_id=video_id)

        return updated or video
