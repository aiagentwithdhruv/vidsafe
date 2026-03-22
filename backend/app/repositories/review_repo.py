"""Repository for ``review_queue_items`` and ``moderator_actions`` tables."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class ReviewRepo:
    """Review queue management and moderator action audit trail."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.review_table = "review_queue_items"
        self.action_table = "moderator_actions"

    # ------------------------------------------------------------------
    # review_queue_items
    # ------------------------------------------------------------------

    async def create(self, org_id: str, data: dict) -> dict | None:
        """Add a video to the review queue."""
        try:
            result = (
                self.client.table(self.review_table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info(
                "review_item_created",
                org_id=org_id,
                video_id=data.get("video_id"),
                severity=data.get("severity"),
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("review_item_create_failed", org_id=org_id)
            raise

    async def get_by_id(self, org_id: str, item_id: str) -> dict | None:
        """Fetch a single review queue item."""
        try:
            result = (
                self.client.table(self.review_table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("id", item_id)
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("review_item_get_failed", item_id=item_id)
            return None

    async def list(
        self,
        org_id: str,
        *,
        status: str | None = None,
        severity: str | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[dict], str | None]:
        """List review items with optional status/severity filters."""
        try:
            query = (
                self.client.table(self.review_table)
                .select("*", count="exact")
                .eq("organization_id", org_id)
                .order("priority_score", desc=True)
                .order("created_at", desc=True)
                .limit(limit)
            )
            if status:
                query = query.eq("status", status)
            if severity:
                query = query.eq("severity", severity)
            if cursor:
                query = query.lt("created_at", cursor)

            result = query.execute()
            rows = result.data or []
            next_cursor = rows[-1]["created_at"] if rows else None
            return rows, next_cursor
        except Exception:
            logger.exception("review_item_list_failed", org_id=org_id)
            raise

    async def claim(self, org_id: str, item_id: str, user_id: str) -> dict | None:
        """Claim a review item for a moderator."""
        try:
            now = datetime.now(timezone.utc).isoformat()
            result = (
                self.client.table(self.review_table)
                .update({
                    "status": "claimed",
                    "claimed_by": user_id,
                    "claimed_at": now,
                    "updated_at": now,
                })
                .eq("organization_id", org_id)
                .eq("id", item_id)
                .eq("status", "pending")
                .execute()
            )
            if result.data:
                logger.info("review_item_claimed", item_id=item_id, user_id=user_id)
                return result.data[0]
            logger.warning("review_item_claim_failed_not_pending", item_id=item_id)
            return None
        except Exception:
            logger.exception("review_item_claim_failed", item_id=item_id)
            raise

    async def update_status(
        self,
        org_id: str,
        item_id: str,
        status: str,
    ) -> dict | None:
        """Transition a review item to a new status."""
        try:
            result = (
                self.client.table(self.review_table)
                .update({
                    "status": status,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                })
                .eq("organization_id", org_id)
                .eq("id", item_id)
                .execute()
            )
            logger.info("review_item_status_updated", item_id=item_id, status=status)
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("review_item_update_status_failed", item_id=item_id)
            raise

    async def get_stats(self, org_id: str) -> dict[str, int]:
        """Return counts grouped by review status for the org."""
        try:
            result = (
                self.client.table(self.review_table)
                .select("status", count="exact")
                .eq("organization_id", org_id)
                .execute()
            )
            stats: dict[str, int] = {"pending": 0, "claimed": 0, "decided": 0}
            for row in result.data or []:
                s = row["status"]
                stats[s] = stats.get(s, 0) + 1
            return stats
        except Exception:
            logger.exception("review_stats_failed", org_id=org_id)
            raise

    # ------------------------------------------------------------------
    # moderator_actions
    # ------------------------------------------------------------------

    async def create_action(self, org_id: str, data: dict) -> dict | None:
        """Record a moderator action (audit trail)."""
        try:
            result = (
                self.client.table(self.action_table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info(
                "moderator_action_created",
                org_id=org_id,
                video_id=data.get("video_id"),
                action=data.get("action"),
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("moderator_action_create_failed", org_id=org_id)
            raise

    async def list_actions_by_video(
        self,
        org_id: str,
        video_id: str,
        *,
        limit: int = 50,
    ) -> list[dict]:
        """Return all moderator actions for a video, newest first."""
        try:
            result = (
                self.client.table(self.action_table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("video_id", video_id)
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return result.data or []
        except Exception:
            logger.exception("moderator_actions_list_failed", video_id=video_id)
            raise
