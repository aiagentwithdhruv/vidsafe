"""Repository for the ``api_keys`` table."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class ApiKeyRepo:
    """CRUD + lifecycle helpers for API keys."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "api_keys"

    async def create(self, org_id: str, data: dict) -> dict | None:
        """Insert a new API key record.

        *data* must include ``key_hash``, ``key_prefix``, ``name``.
        """
        try:
            result = (
                self.client.table(self.table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info("api_key_created", org_id=org_id, prefix=data.get("key_prefix"))
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("api_key_create_failed", org_id=org_id)
            raise

    async def get_by_key_hash(self, key_hash: str) -> dict | None:
        """Look up an API key by its hash (used for auth — not org-scoped)."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("key_hash", key_hash)
                .eq("status", "active")
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("api_key_get_by_hash_failed")
            return None

    async def list(
        self,
        org_id: str,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict]:
        """List API keys for an org."""
        try:
            query = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .order("created_at", desc=True)
                .limit(limit)
            )
            if status:
                query = query.eq("status", status)
            result = query.execute()
            return result.data or []
        except Exception:
            logger.exception("api_key_list_failed", org_id=org_id)
            raise

    async def update(self, org_id: str, key_id: str, updates: dict) -> dict | None:
        """Partial update of an API key."""
        try:
            updates["updated_at"] = datetime.now(timezone.utc).isoformat()
            result = (
                self.client.table(self.table)
                .update(updates)
                .eq("organization_id", org_id)
                .eq("id", key_id)
                .execute()
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("api_key_update_failed", key_id=key_id)
            raise

    async def revoke(self, org_id: str, key_id: str) -> dict | None:
        """Revoke an API key."""
        try:
            result = (
                self.client.table(self.table)
                .update({
                    "status": "revoked",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                })
                .eq("organization_id", org_id)
                .eq("id", key_id)
                .execute()
            )
            logger.info("api_key_revoked", key_id=key_id)
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("api_key_revoke_failed", key_id=key_id)
            raise

    async def increment_requests(self, key_id: str) -> None:
        """Bump ``total_requests`` and ``last_used_at`` for a key.

        Uses an RPC for atomicity, with a read-write fallback.
        """
        try:
            self.client.rpc(
                "increment_api_key_requests",
                {"key_id": key_id},
            ).execute()
            return
        except Exception:
            logger.warning("api_key_increment_rpc_unavailable", key_id=key_id)

        # Fallback
        try:
            row = (
                self.client.table(self.table)
                .select("total_requests")
                .eq("id", key_id)
                .single()
                .execute()
            )
            current = (row.data or {}).get("total_requests", 0)
            self.client.table(self.table).update({
                "total_requests": current + 1,
                "last_used_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }).eq("id", key_id).execute()
        except Exception:
            logger.exception("api_key_increment_fallback_failed", key_id=key_id)
