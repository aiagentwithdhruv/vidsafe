"""Repository for the ``processing_jobs`` table."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class JobRepo:
    """CRUD + status helpers for async processing jobs."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "processing_jobs"

    async def create(self, org_id: str, data: dict) -> dict | None:
        """Insert a new processing job."""
        try:
            result = (
                self.client.table(self.table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info(
                "job_created",
                org_id=org_id,
                video_id=data.get("video_id"),
                job_type=data.get("job_type"),
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("job_create_failed", org_id=org_id)
            raise

    async def update_status(
        self,
        job_id: str,
        status: str,
        *,
        worker_id: str | None = None,
        error_message: str | None = None,
    ) -> dict | None:
        """Transition a job to a new status."""
        try:
            now = datetime.now(timezone.utc).isoformat()
            payload: dict = {"status": status}

            if status == "running":
                payload["started_at"] = now
            if status in ("completed", "failed", "cancelled"):
                payload["completed_at"] = now
            if worker_id is not None:
                payload["worker_id"] = worker_id
            if error_message is not None:
                payload["error_message"] = error_message

            result = (
                self.client.table(self.table)
                .update(payload)
                .eq("id", job_id)
                .execute()
            )
            logger.info("job_status_updated", job_id=job_id, status=status)
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("job_update_status_failed", job_id=job_id, status=status)
            raise

    async def get_by_video(
        self,
        video_id: str,
        *,
        job_type: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        """Return all jobs for a video, optionally filtered by type."""
        try:
            query = (
                self.client.table(self.table)
                .select("*")
                .eq("video_id", video_id)
                .order("created_at", desc=False)
                .limit(limit)
            )
            if job_type:
                query = query.eq("job_type", job_type)
            result = query.execute()
            return result.data or []
        except Exception:
            logger.exception("job_get_by_video_failed", video_id=video_id)
            raise

    async def get_pending_count(self, org_id: str) -> int:
        """Return the number of queued + running jobs for an org."""
        try:
            result = (
                self.client.table(self.table)
                .select("id", count="exact")
                .eq("organization_id", org_id)
                .in_("status", ["queued", "running"])
                .execute()
            )
            return result.count or 0
        except Exception:
            logger.exception("job_pending_count_failed", org_id=org_id)
            raise
