"""Repository for the ``signal_fusion_results`` table."""

from __future__ import annotations

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class FusionRepo:
    """CRUD for signal fusion results (one per video)."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "signal_fusion_results"

    async def create(self, org_id: str, data: dict) -> dict | None:
        """Insert signal fusion results for a video."""
        try:
            result = (
                self.client.table(self.table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info(
                "fusion_result_created",
                org_id=org_id,
                video_id=data.get("video_id"),
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("fusion_result_create_failed", org_id=org_id)
            raise

    async def get_by_video_id(self, org_id: str, video_id: str) -> dict | None:
        """Fetch the fusion result for a specific video."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("video_id", video_id)
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("fusion_result_get_failed", video_id=video_id)
            return None
