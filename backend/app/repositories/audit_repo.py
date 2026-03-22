"""Repository for ``audit_logs`` and ``ai_decision_logs`` tables."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class AuditRepo:
    """Audit trail and AI inference cost tracking."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.audit_table = "audit_logs"
        self.ai_table = "ai_decision_logs"

    # ------------------------------------------------------------------
    # audit_logs
    # ------------------------------------------------------------------

    async def create_audit_log(self, org_id: str, data: dict) -> dict | None:
        """Record an audit log entry."""
        try:
            result = (
                self.client.table(self.audit_table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("audit_log_create_failed", org_id=org_id, action=data.get("action"))
            raise

    async def list_audit_logs(
        self,
        org_id: str,
        *,
        action: str | None = None,
        resource_type: str | None = None,
        actor_id: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[dict], str | None]:
        """List audit logs with optional filters and cursor pagination."""
        try:
            query = (
                self.client.table(self.audit_table)
                .select("*", count="exact")
                .eq("organization_id", org_id)
                .order("created_at", desc=True)
                .limit(limit)
            )
            if action:
                query = query.eq("action", action)
            if resource_type:
                query = query.eq("resource_type", resource_type)
            if actor_id:
                query = query.eq("actor_id", actor_id)
            if cursor:
                query = query.lt("created_at", cursor)

            result = query.execute()
            rows = result.data or []
            next_cursor = rows[-1]["created_at"] if rows else None
            return rows, next_cursor
        except Exception:
            logger.exception("audit_logs_list_failed", org_id=org_id)
            raise

    # ------------------------------------------------------------------
    # ai_decision_logs
    # ------------------------------------------------------------------

    async def create_ai_log(self, org_id: str, data: dict) -> dict | None:
        """Record an AI inference log entry (cost, latency, model)."""
        try:
            result = (
                self.client.table(self.ai_table)
                .insert({"organization_id": org_id, **data})
                .execute()
            )
            return result.data[0] if result.data else None
        except Exception:
            logger.exception(
                "ai_log_create_failed",
                org_id=org_id,
                video_id=data.get("video_id"),
                stage=data.get("stage"),
            )
            raise

    async def list_ai_logs(
        self,
        org_id: str,
        video_id: str,
        *,
        limit: int = 100,
    ) -> list[dict]:
        """Return all AI logs for a specific video."""
        try:
            result = (
                self.client.table(self.ai_table)
                .select("*")
                .eq("organization_id", org_id)
                .eq("video_id", video_id)
                .order("created_at", desc=False)
                .limit(limit)
                .execute()
            )
            return result.data or []
        except Exception:
            logger.exception("ai_logs_list_failed", video_id=video_id)
            raise

    async def get_cost_summary(self, org_id: str, days: int = 30) -> dict:
        """Aggregate AI costs over the last *N* days.

        Returns ``{total_cost_usd, total_calls, by_stage: {stage: cost}}``.
        """
        try:
            cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            result = (
                self.client.table(self.ai_table)
                .select("stage, cost_usd, success")
                .eq("organization_id", org_id)
                .gte("created_at", cutoff)
                .execute()
            )
            rows = result.data or []
            total_cost: float = 0.0
            total_calls: int = 0
            by_stage: dict[str, float] = {}

            for row in rows:
                cost = row.get("cost_usd") or 0.0
                stage = row.get("stage", "unknown")
                total_cost += cost
                total_calls += 1
                by_stage[stage] = by_stage.get(stage, 0.0) + cost

            return {
                "total_cost_usd": round(total_cost, 4),
                "total_calls": total_calls,
                "by_stage": {k: round(v, 4) for k, v in by_stage.items()},
                "days": days,
            }
        except Exception:
            logger.exception("ai_cost_summary_failed", org_id=org_id)
            raise
