"""Repository for the ``users`` table."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class UserRepo:
    """CRUD for dashboard users (moderators, admins, leads, viewers)."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "users"

    async def create(self, org_id: str, data: dict) -> dict | None:
        """Insert a new user."""
        try:
            result = (
                self.client.table(self.table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info("user_created", org_id=org_id, email=data.get("email"))
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("user_create_failed", org_id=org_id)
            raise

    async def get_by_id(self, org_id: str, user_id: str) -> dict | None:
        """Fetch a user by id within an org."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("id", user_id)
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("user_get_by_id_failed", user_id=user_id)
            return None

    async def get_by_email(self, org_id: str, email: str) -> dict | None:
        """Fetch a user by email within an org."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("email", email)
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("user_get_by_email_failed", email=email)
            return None

    async def list(
        self,
        org_id: str,
        *,
        role: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[dict], str | None]:
        """List users in an org with optional role filter."""
        try:
            query = (
                self.client.table(self.table)
                .select("*", count="exact")
                .eq("organization_id", org_id)
                .order("created_at", desc=True)
                .limit(limit)
            )
            if role:
                query = query.eq("role", role)
            if cursor:
                query = query.lt("created_at", cursor)

            result = query.execute()
            rows = result.data or []
            next_cursor = rows[-1]["created_at"] if rows else None
            return rows, next_cursor
        except Exception:
            logger.exception("user_list_failed", org_id=org_id)
            raise

    async def update(self, org_id: str, user_id: str, updates: dict) -> dict | None:
        """Partial update of user fields."""
        try:
            updates["updated_at"] = datetime.now(timezone.utc).isoformat()
            result = (
                self.client.table(self.table)
                .update(updates)
                .eq("organization_id", org_id)
                .eq("id", user_id)
                .execute()
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("user_update_failed", user_id=user_id)
            raise

    async def delete(self, org_id: str, user_id: str) -> bool:
        """Hard-delete a user from the org."""
        try:
            result = (
                self.client.table(self.table)
                .delete()
                .eq("organization_id", org_id)
                .eq("id", user_id)
                .execute()
            )
            deleted = bool(result.data)
            logger.info("user_deleted", user_id=user_id, success=deleted)
            return deleted
        except Exception:
            logger.exception("user_delete_failed", user_id=user_id)
            raise
