"""Repository for the ``analytics_daily`` table."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import structlog

from app.integrations.supabase_client import get_supabase

logger = structlog.get_logger(__name__)


class AnalyticsRepo:
    """Pre-computed daily analytics aggregates."""

    def __init__(self) -> None:
        self.client = get_supabase()
        self.table = "analytics_daily"

    async def upsert_daily(self, org_id: str, day: date, data: dict) -> dict | None:
        """Insert or update a daily analytics row.

        Uses the ``(organization_id, date)`` unique constraint for upsert.
        """
        try:
            payload = {
                "organization_id": org_id,
                "date": day.isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                **data,
            }
            result = (
                self.client.table(self.table)
                .upsert(payload, on_conflict="organization_id,date")
                .execute()
            )
            logger.info("analytics_daily_upserted", org_id=org_id, date=day.isoformat())
            return result.data[0] if result.data else None
        except Exception:
            logger.exception("analytics_daily_upsert_failed", org_id=org_id, date=day.isoformat())
            raise

    async def get_range(
        self,
        org_id: str,
        start_date: date,
        end_date: date,
    ) -> list[dict]:
        """Return daily rows for a date range (inclusive)."""
        try:
            result = (
                self.client.table(self.table)
                .select("*")
                .eq("organization_id", org_id)
                .gte("date", start_date.isoformat())
                .lte("date", end_date.isoformat())
                .order("date", desc=False)
                .execute()
            )
            return result.data or []
        except Exception:
            logger.exception(
                "analytics_get_range_failed",
                org_id=org_id,
                start=start_date.isoformat(),
                end=end_date.isoformat(),
            )
            raise

    async def get_dashboard(self, org_id: str, days: int = 30) -> list[dict]:
        """Convenience wrapper: last *N* days of analytics for the dashboard."""
        end = date.today()
        start = end - timedelta(days=days - 1)
        return await self.get_range(org_id, start, end)
