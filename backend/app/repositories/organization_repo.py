"""Repository for the ``organizations`` table."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class OrganizationRepo:
    """CRUD + usage tracking for organizations."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "organizations"

    async def create(self, data: dict) -> dict | None:
        """Insert a new organization."""
        try:
            result = self.client.table(self.table).insert(data).execute()
            logger.info("organization_created", slug=data.get("slug"))
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("organization_create_failed")
            raise

    async def get_by_id(self, org_id: str) -> dict | None:
        """Fetch an organization by id."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("id", org_id)
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("organization_get_by_id_failed", org_id=org_id)
            return None

    async def get_by_slug(self, slug: str) -> dict | None:
        """Fetch an organization by its unique slug."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("slug", slug)
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("organization_get_by_slug_failed", slug=slug)
            return None

    async def update(self, org_id: str, updates: dict) -> dict | None:
        """Partial update of organization fields."""
        try:
            updates["updated_at"] = datetime.now(timezone.utc).isoformat()
            result = (
                self.client.table(self.table)
                .update(updates)
                .eq("id", org_id)
                .execute()
            )
            logger.info("organization_updated", org_id=org_id)
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("organization_update_failed", org_id=org_id)
            raise

    async def increment_minutes_used(self, org_id: str, minutes: float) -> dict | None:
        """Atomically increment ``monthly_minutes_used`` via RPC.

        Falls back to a read-then-write if the RPC is not available.
        """
        try:
            # Attempt atomic increment via Postgres RPC
            result = self.client.rpc(
                "increment_minutes_used",
                {"org_id": org_id, "minutes_to_add": minutes},
            ).execute()
            if result.data:
                logger.info("minutes_incremented_rpc", org_id=org_id, minutes=minutes)
                return result.data[0] if isinstance(result.data, list) else result.data
        except Exception:
            logger.warning("minutes_increment_rpc_unavailable", org_id=org_id)

        # Fallback: read-then-write (not perfectly atomic but functional)
        try:
            org = await self.get_by_id(org_id)
            if not org:
                return None
            new_total = (org.get("monthly_minutes_used") or 0) + minutes
            return await self.update(org_id, {"monthly_minutes_used": new_total})
        except Exception:
            logger.exception("minutes_increment_fallback_failed", org_id=org_id)
            raise
