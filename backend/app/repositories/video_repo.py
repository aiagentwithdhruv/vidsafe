"""Repository for the ``videos`` table."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class VideoRepo:
    """CRUD + status helpers for the videos table."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "videos"

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    async def create(self, org_id: str, data: dict) -> dict | None:
        """Insert a new video record."""
        try:
            result = (
                self.client.table(self.table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info("video_created", org_id=org_id, video_id=result.data[0]["id"] if result.data else None)
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("video_create_failed", org_id=org_id)
            raise

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_id(self, org_id: str, video_id: str) -> dict | None:
        """Fetch a single video by id (soft-delete aware)."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("id", video_id)
                .is_("deleted_at", "null")
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("video_get_by_id_failed", org_id=org_id, video_id=video_id)
            return None

    async def list(
        self,
        org_id: str,
        *,
        status: str | None = None,
        priority: str | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[dict], str | None]:
        """List videos with optional status/priority filters and cursor pagination.

        Returns ``(rows, next_cursor)`` where *next_cursor* is the
        ``created_at`` value of the last row (ISO string) or ``None``.
        """
        try:
            query = (
                self.client.table(self.table)
                .select("*", count="exact")
                .eq("organization_id", org_id)
                .is_("deleted_at", "null")
                .order("created_at", desc=True)
                .limit(limit)
            )
            if status:
                query = query.eq("status", status)
            if priority:
                query = query.eq("priority", priority)
            if cursor:
                query = query.lt("created_at", cursor)

            result = query.execute()
            rows = result.data or []
            next_cursor = rows[-1]["created_at"] if rows else None
            return rows, next_cursor
        except Exception:
            logger.exception("video_list_failed", org_id=org_id)
            raise

    async def count_by_status(self, org_id: str) -> dict[str, int]:
        """Return a mapping of ``{status: count}`` for the org."""
        try:
            result = (
                self.client.table(self.table)
                .select("status", count="exact")
                .eq("organization_id", org_id)
                .is_("deleted_at", "null")
                .execute()
            )
            counts: dict[str, int] = {}
            for row in result.data or []:
                s = row["status"]
                counts[s] = counts.get(s, 0) + 1
            return counts
        except Exception:
            logger.exception("video_count_by_status_failed", org_id=org_id)
            raise

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    async def update_status(
        self,
        org_id: str,
        video_id: str,
        status: str,
        *,
        error_message: str | None = None,
    ) -> dict | None:
        """Transition a video to a new pipeline status."""
        try:
            payload: dict = {
                "status": status,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            if status == "decided":
                payload["processing_completed_at"] = datetime.now(timezone.utc).isoformat()
            if error_message is not None:
                payload["error_message"] = error_message

            result = (
                self.client.table(self.table)
                .update(payload)
                .eq("organization_id", org_id)
                .eq("id", video_id)
                .execute()
            )
            logger.info("video_status_updated", video_id=video_id, status=status)
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("video_update_status_failed", video_id=video_id, status=status)
            raise

    async def update_field(self, org_id: str, video_id: str, updates: dict) -> dict | None:
        """Generic partial update for arbitrary fields."""
        try:
            updates["updated_at"] = datetime.now(timezone.utc).isoformat()
            result = (
                self.client.table(self.table)
                .update(updates)
                .eq("organization_id", org_id)
                .eq("id", video_id)
                .execute()
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("video_update_field_failed", video_id=video_id)
            raise

    # ------------------------------------------------------------------
    # Soft delete
    # ------------------------------------------------------------------

    async def delete(self, org_id: str, video_id: str) -> bool:
        """Soft-delete a video by setting ``deleted_at``."""
        try:
            result = (
                self.client.table(self.table)
                .update({
                    "deleted_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                })
                .eq("organization_id", org_id)
                .eq("id", video_id)
                .execute()
            )
            deleted = bool(result.data)
            logger.info("video_soft_deleted", video_id=video_id, success=deleted)
            return deleted
        except Exception:
            logger.exception("video_delete_failed", video_id=video_id)
            raise
