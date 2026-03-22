"""Repository for ``webhook_endpoints`` and ``webhook_deliveries`` tables."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class WebhookRepo:
    """CRUD for webhook endpoints and delivery log."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.endpoint_table = "webhook_endpoints"
        self.delivery_table = "webhook_deliveries"

    # ------------------------------------------------------------------
    # webhook_endpoints
    # ------------------------------------------------------------------

    async def create_endpoint(self, org_id: str, data: dict) -> dict | None:
        """Register a new webhook endpoint."""
        try:
            result = (
                self.client.table(self.endpoint_table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            logger.info("webhook_endpoint_created", org_id=org_id, url=data.get("url"))
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("webhook_endpoint_create_failed", org_id=org_id)
            raise

    async def get_endpoint(self, org_id: str, endpoint_id: str) -> dict | None:
        """Fetch a single webhook endpoint."""
        try:
            result = (
                self.client.table(self.endpoint_table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("id", endpoint_id)
                .single()
                .execute()
            )
            return result.data
        except Exception:
            logger.exception("webhook_endpoint_get_failed", endpoint_id=endpoint_id)
            return None

    async def list_endpoints(
        self,
        org_id: str,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict]:
        """List webhook endpoints for an org."""
        try:
            query = (
                self.client.table(self.endpoint_table)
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
            logger.exception("webhook_endpoints_list_failed", org_id=org_id)
            raise

    async def update_endpoint(
        self,
        org_id: str,
        endpoint_id: str,
        updates: dict,
    ) -> dict | None:
        """Partial update of a webhook endpoint."""
        try:
            updates["updated_at"] = datetime.now(timezone.utc).isoformat()
            result = (
                self.client.table(self.endpoint_table)
                .update(updates)
                .eq("organization_id", org_id)
                .eq("id", endpoint_id)
                .execute()
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("webhook_endpoint_update_failed", endpoint_id=endpoint_id)
            raise

    async def delete_endpoint(self, org_id: str, endpoint_id: str) -> bool:
        """Hard-delete a webhook endpoint."""
        try:
            result = (
                self.client.table(self.endpoint_table)
                .delete()
                .eq("organization_id", org_id)
                .eq("id", endpoint_id)
                .execute()
            )
            deleted = bool(result.data)
            logger.info("webhook_endpoint_deleted", endpoint_id=endpoint_id, success=deleted)
            return deleted
        except Exception:
            logger.exception("webhook_endpoint_delete_failed", endpoint_id=endpoint_id)
            raise

    # ------------------------------------------------------------------
    # webhook_deliveries
    # ------------------------------------------------------------------

    async def create_delivery(self, org_id: str, data: dict) -> dict | None:
        """Log a webhook delivery attempt."""
        try:
            result = (
                self.client.table(self.delivery_table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("webhook_delivery_create_failed", org_id=org_id)
            raise

    async def list_deliveries(
        self,
        org_id: str,
        webhook_id: str,
        *,
        limit: int = 50,
    ) -> list[dict]:
        """List delivery attempts for a specific webhook endpoint."""
        try:
            result = (
                self.client.table(self.delivery_table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("webhook_id", webhook_id)
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return result.data or []
        except Exception:
            logger.exception("webhook_deliveries_list_failed", webhook_id=webhook_id)
            raise

    async def get_active_webhooks_for_event(
        self,
        org_id: str,
        event: str,
    ) -> list[dict]:
        """Return all active endpoints subscribed to a given event type.

        Uses the Postgres ``@>`` (contains) operator on the ``events`` array.
        """
        try:
            result = (
                self.client.table(self.endpoint_table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("status", "active")
                .contains("events", [event])
                .execute()
            )
            return result.data or []
        except Exception:
            logger.exception(
                "webhook_active_for_event_failed",
                org_id=org_id,
                event=event,
            )
            raise
