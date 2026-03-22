"""Repository for the ``moderation_decisions`` table."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class DecisionRepo:
    """CRUD for moderation decisions (one per video)."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "moderation_decisions"

    async def create(self, org_id: str, data: dict) -> dict | None:
        """Insert a new moderation decision."""
        try:
            result = (
                self.client.table(self.table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info(
                "decision_created",
                org_id=org_id,
                video_id=data.get("video_id"),
                action=data.get("action"),
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("decision_create_failed", org_id=org_id)
            raise

    async def get_by_video_id(self, org_id: str, video_id: str) -> dict | None:
        """Fetch the decision for a specific video."""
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
            logger.exception("decision_get_by_video_failed", video_id=video_id)
            return None

    async def update(self, org_id: str, decision_id: str, updates: dict) -> dict | None:
        """Update an existing decision (e.g. human override)."""
        try:
            updates["updated_at"] = datetime.now(timezone.utc).isoformat()
            result = (
                self.client.table(self.table)
                .update(updates)
                .eq("organization_id", org_id)
                .eq("id", decision_id)
                .execute()
            )
            logger.info("decision_updated", decision_id=decision_id)
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("decision_update_failed", decision_id=decision_id)
            raise

    async def list(
        self,
        org_id: str,
        *,
        action: str | None = None,
        auto_moderated: bool | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[dict], str | None]:
        """List decisions with optional action/auto_moderated filters."""
        try:
            query = (
                self.client.table(self.table)
                .select("*", count="exact")
                .eq("organization_id", org_id)
                .order("created_at", desc=True)
                .limit(limit)
            )
            if action:
                query = query.eq("action", action)
            if auto_moderated is not None:
                query = query.eq("auto_moderated", auto_moderated)
            if cursor:
                query = query.lt("created_at", cursor)

            result = query.execute()
            rows = result.data or []
            next_cursor = rows[-1]["created_at"] if rows else None
            return rows, next_cursor
        except Exception:
            logger.exception("decision_list_failed", org_id=org_id)
            raise
