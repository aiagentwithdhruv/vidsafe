"""Repository for the ``moderation_policies`` table."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class PolicyRepo:
    """CRUD + lifecycle helpers for moderation policies."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "moderation_policies"

    async def create(self, org_id: str, data: dict) -> dict | None:
        """Insert a new policy (defaults to ``draft`` status)."""
        try:
            result = (
                self.client.table(self.table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info("policy_created", org_id=org_id, name=data.get("name"))
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("policy_create_failed", org_id=org_id)
            raise

    async def get_by_id(self, org_id: str, policy_id: str) -> dict | None:
        """Fetch a single policy by id."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("id", policy_id)
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("policy_get_by_id_failed", policy_id=policy_id)
            return None

    async def list(
        self,
        org_id: str,
        *,
        status: str | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[dict], str | None]:
        """List policies with optional status filter and cursor pagination."""
        try:
            query = (
                self.client.table(self.table)
                .select("*", count="exact")
                .eq("organization_id", org_id)
                .order("created_at", desc=True)
                .limit(limit)
            )
            if status:
                query = query.eq("status", status)
            if cursor:
                query = query.lt("created_at", cursor)

            result = query.execute()
            rows = result.data or []
            next_cursor = rows[-1]["created_at"] if rows else None
            return rows, next_cursor
        except Exception:
            logger.exception("policy_list_failed", org_id=org_id)
            raise

    async def get_active(self, org_id: str) -> dict | None:
        """Return the single active policy for the org (or None)."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("status", "active")
                .limit(1)
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("policy_get_active_failed", org_id=org_id)
            return None

    async def activate(self, org_id: str, policy_id: str) -> dict | None:
        """Activate a policy — archives the currently active one first.

        Only one policy may be ``active`` per org at a time.
        """
        try:
            # Archive current active policy (if any)
            self.client.table(self.table).update({
                "status": "archived",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }).eq("organization_id", org_id).eq("status", "active").execute()

            # Activate the target policy
            now = datetime.now(timezone.utc).isoformat()
            result = (
                self.client.table(self.table)
                .update({
                    "status": "active",
                    "activated_at": now,
                    "updated_at": now,
                })
                .eq("organization_id", org_id)
                .eq("id", policy_id)
                .execute()
            )
            logger.info("policy_activated", org_id=org_id, policy_id=policy_id)
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("policy_activate_failed", policy_id=policy_id)
            raise

    async def archive(self, org_id: str, policy_id: str) -> dict | None:
        """Archive a policy."""
        try:
            result = (
                self.client.table(self.table)
                .update({
                    "status": "archived",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                })
                .eq("organization_id", org_id)
                .eq("id", policy_id)
                .execute()
            )
            logger.info("policy_archived", policy_id=policy_id)
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("policy_archive_failed", policy_id=policy_id)
            raise

    async def get_latest_version(self, org_id: str) -> int:
        """Return the highest version number for this org's policies.

        Returns ``0`` if no policies exist yet.
        """
        try:
            result = (
                self.client.table(self.table)
                .select("version")
                .eq("organization_id", org_id)
                .order("version", desc=True)
                .limit(1)
                .execute()
            )
            if result.data:
                return int(result.data[0]["version"])
            return 0
        except Exception:
            logger.exception("policy_get_latest_version_failed", org_id=org_id)
            raise
