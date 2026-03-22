"""Repository for the ``visual_analysis_results`` table."""

from __future__ import annotations

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class VisualResultRepo:
    """Bulk-insert and query helpers for per-frame visual analysis."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "visual_analysis_results"

    async def bulk_create(self, org_id: str, rows: list[dict]) -> list[dict]:
        """Insert many frame-level results in a single batch.

        Each dict in *rows* must include ``video_id``, ``frame_index``, etc.
        ``organization_id`` is injected automatically.
        """
        if not rows:
            return []
        try:
            payload = [{"organization_id": org_id, **r} for r in rows]
            result = self.client.table(self.table).insert(payload).execute()
            logger.info(
                "visual_results_bulk_created",
                org_id=org_id,
                count=len(result.data or []),
                video_id=rows[0].get("video_id"),
            )
            return result.data or []
        except Exception:
            logger.exception("visual_results_bulk_create_failed", org_id=org_id, count=len(rows))
            raise

    async def get_by_video_id(
        self,
        org_id: str,
        video_id: str,
        *,
        limit: int = 1000,
    ) -> list[dict]:
        """Return all frame results for a video, ordered by frame_index."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("video_id", video_id)
                .order("frame_index", desc=False)
                .limit(limit)
                .execute()
            )
            return result.data or []
        except Exception:
            logger.exception("visual_results_get_failed", video_id=video_id)
            raise

    async def get_flagged_frames(
        self,
        org_id: str,
        video_id: str,
        min_nsfw_score: float = 0.5,
    ) -> list[dict]:
        """Return frames where ``nsfw_score >= min_nsfw_score``."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("video_id", video_id)
                .gte("nsfw_score", min_nsfw_score)
                .order("nsfw_score", desc=True)
                .execute()
            )
            return result.data or []
        except Exception:
            logger.exception(
                "visual_results_flagged_failed",
                video_id=video_id,
                min_nsfw_score=min_nsfw_score,
            )
            raise
