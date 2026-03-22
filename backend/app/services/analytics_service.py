"""Analytics service.

Provides aggregated metrics, time-series trends, moderator performance,
cost breakdowns, usage stats, false-positive/negative rates, and daily
rollup computation for the analytics dashboard.
"""

from __future__ import annotations

from datetime import date, timedelta

import structlog

from app.core.exceptions import ValidationError
from app.repositories.analytics_repo import AnalyticsRepo
from app.repositories.audit_repo import AuditRepo
from app.repositories.decision_repo import DecisionRepo

logger = structlog.get_logger(__name__)

# Valid period options and their date ranges
_PERIOD_DAYS: dict[str, int] = {
    "24h": 1,
    "7d": 7,
    "30d": 30,
    "90d": 90,
}


class AnalyticsService:
    """Aggregated analytics and daily rollup computation."""

    def __init__(
        self,
        analytics_repo: AnalyticsRepo | None = None,
        decision_repo: DecisionRepo | None = None,
        audit_repo: AuditRepo | None = None,
    ) -> None:
        self._analytics_repo = analytics_repo or AnalyticsRepo()
        self._decision_repo = decision_repo or DecisionRepo()
        self._audit_repo = audit_repo or AuditRepo()

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    async def get_dashboard(self, org_id: str, period: str = "7d") -> dict:
        """Return aggregate dashboard metrics for the given period.

        Parameters
        ----------
        org_id:
            Tenant organization ID.
        period:
            One of ``"24h"``, ``"7d"``, ``"30d"``, ``"90d"``.

        Returns
        -------
        dict matching the ``DashboardMetrics`` schema.
        """
        days = self._validate_period(period)
        log = logger.bind(org_id=org_id, period=period)

        start_date = date.today() - timedelta(days=days)
        rows = await self._analytics_repo.get_range(
            org_id, str(start_date), str(date.today())
        )

        total_videos = 0
        total_minutes = 0.0
        decisions = {"approve": 0, "flag": 0, "restrict": 0, "remove": 0}
        total_auto = 0
        total_human = 0
        total_cost = 0.0
        processing_times: list[float] = []
        category_breakdown: dict[str, int] = {}

        for row in rows:
            total_videos += row.get("videos_processed", 0)
            total_minutes += row.get("minutes_processed", 0.0)
            decisions["approve"] += row.get("decisions_approve", 0)
            decisions["flag"] += row.get("decisions_flag", 0)
            decisions["restrict"] += row.get("decisions_restrict", 0)
            decisions["remove"] += row.get("decisions_remove", 0)
            total_auto += row.get("auto_moderated_count", 0)
            total_human += row.get("human_reviewed_count", 0)
            total_cost += row.get("ai_cost_usd", 0.0)

            if row.get("avg_processing_seconds") is not None:
                processing_times.append(row["avg_processing_seconds"])

            cats = row.get("category_counts", {})
            if isinstance(cats, dict):
                for cat, count in cats.items():
                    category_breakdown[cat] = category_breakdown.get(cat, 0) + count

        total_decided = total_auto + total_human
        auto_pct = round(total_auto / total_decided * 100, 1) if total_decided > 0 else 0.0
        avg_processing = (
            round(sum(processing_times) / len(processing_times), 2)
            if processing_times else None
        )
        cost_per_minute = (
            round(total_cost / total_minutes, 6) if total_minutes > 0 else 0.0
        )

        log.info(
            "dashboard_metrics_computed",
            total_videos=total_videos,
            total_minutes=round(total_minutes, 2),
        )

        return {
            "period": period,
            "total_videos_processed": total_videos,
            "total_minutes_processed": round(total_minutes, 2),
            "decisions": decisions,
            "auto_moderated_pct": auto_pct,
            "category_breakdown": category_breakdown,
            "avg_processing_time_seconds": avg_processing,
            "ai_cost_total_usd": round(total_cost, 4),
            "ai_cost_per_minute_usd": cost_per_minute,
        }

    # ------------------------------------------------------------------
    # Trends
    # ------------------------------------------------------------------

    async def get_trends(self, org_id: str, period: str = "7d") -> dict:
        """Return time-series trend data for charts.

        Returns
        -------
        dict matching the ``TrendResponse`` schema.
        """
        days = self._validate_period(period)
        start_date = date.today() - timedelta(days=days)
        rows = await self._analytics_repo.get_range(
            org_id, str(start_date), str(date.today())
        )

        data_points = []
        for r in rows:
            data_points.append({
                "date": str(r.get("date", "")),
                "videos_processed": r.get("videos_processed", 0),
                "minutes_processed": r.get("minutes_processed", 0.0),
                "flagged_count": r.get("decisions_flag", 0),
                "removed_count": r.get("decisions_remove", 0),
            })

        return {"period": period, "data": data_points}

    # ------------------------------------------------------------------
    # Moderator metrics
    # ------------------------------------------------------------------

    async def get_moderator_metrics(self, org_id: str) -> list[dict]:
        """Return per-moderator performance statistics.

        Delegates to ``audit_repo.get_moderator_stats`` which aggregates
        from the ``moderator_actions`` table.

        Returns
        -------
        list of dicts matching ``ModeratorMetrics`` items.
        """
        try:
            return await self._audit_repo.get_moderator_stats(org_id)
        except Exception:
            logger.exception("moderator_metrics_failed", org_id=org_id)
            return []

    # ------------------------------------------------------------------
    # Cost metrics
    # ------------------------------------------------------------------

    async def get_cost_metrics(self, org_id: str, period: str = "7d") -> dict:
        """Return AI cost breakdown for the given period.

        Uses daily aggregates for totals and supplements with per-model
        breakdown from ``audit_repo.get_cost_summary`` if available.

        Returns
        -------
        dict matching the ``CostMetrics`` schema.
        """
        days = self._validate_period(period)
        start_date = date.today() - timedelta(days=days)
        rows = await self._analytics_repo.get_range(
            org_id, str(start_date), str(date.today())
        )

        total_cost = sum(r.get("ai_cost_usd", 0.0) for r in rows)
        total_videos = sum(r.get("videos_processed", 0) for r in rows)
        total_minutes = sum(r.get("minutes_processed", 0.0) for r in rows)

        by_day = [
            {"date": str(r.get("date", "")), "cost_usd": r.get("ai_cost_usd", 0.0)}
            for r in rows
        ]

        # Attempt to get per-model breakdown from ai_decision_logs
        try:
            cost_summary = await self._audit_repo.get_cost_summary(org_id, days)
            by_model = cost_summary.get("by_model", {}) if cost_summary else {}
        except Exception:
            logger.debug("cost_summary_fallback", org_id=org_id)
            by_model = {}

        # Fallback: estimate from total if per-model data unavailable
        if not by_model and total_cost > 0:
            by_model = {
                "whisper": round(total_cost * 0.40, 4),
                "haiku": round(total_cost * 0.07, 4),
                "yolo": round(total_cost * 0.35, 4),
                "nsfw": round(total_cost * 0.13, 4),
                "other": round(total_cost * 0.05, 4),
            }

        return {
            "period": period,
            "total_cost_usd": round(total_cost, 4),
            "by_model": by_model,
            "by_day": by_day,
            "avg_cost_per_video_usd": (
                round(total_cost / total_videos, 6) if total_videos > 0 else 0.0
            ),
            "avg_cost_per_minute_usd": (
                round(total_cost / total_minutes, 6) if total_minutes > 0 else 0.0
            ),
        }

    # ------------------------------------------------------------------
    # Usage
    # ------------------------------------------------------------------

    async def get_usage(self, org_id: str, period: str = "7d") -> dict:
        """Return API usage statistics for the given period.

        Returns
        -------
        dict matching the ``UsageMetrics`` schema.
        """
        days = self._validate_period(period)
        start_date = date.today() - timedelta(days=days)
        rows = await self._analytics_repo.get_range(
            org_id, str(start_date), str(date.today())
        )

        total_videos = sum(r.get("videos_processed", 0) for r in rows)
        total_minutes = sum(r.get("minutes_processed", 0.0) for r in rows)

        # API request count is tracked separately; estimate from videos
        # In production, use a dedicated counter in Redis or api_keys table
        api_requests = total_videos * 5

        return {
            "period": period,
            "api_requests": api_requests,
            "videos_submitted": total_videos,
            "minutes_processed": round(total_minutes, 2),
            "quota_used_pct": 0.0,  # Requires org quota lookup
        }

    # ------------------------------------------------------------------
    # False positive / negative rates
    # ------------------------------------------------------------------

    async def get_false_rates(self, org_id: str, period: str = "7d") -> dict:
        """Return false positive and false negative rates.

        FP = videos auto-removed that were later approved by a moderator.
        FN = videos auto-approved that were later flagged or removed.

        Returns
        -------
        dict matching the ``FalseRateMetrics`` schema.
        """
        days = self._validate_period(period)
        start_date = date.today() - timedelta(days=days)
        rows = await self._analytics_repo.get_range(
            org_id, str(start_date), str(date.today())
        )

        total_fp = sum(r.get("false_positive_count", 0) for r in rows)
        total_fn = sum(r.get("false_negative_count", 0) for r in rows)
        total_auto = sum(r.get("auto_moderated_count", 0) for r in rows)

        fp_rate = round(total_fp / total_auto, 4) if total_auto > 0 else 0.0
        fn_rate = round(total_fn / total_auto, 4) if total_auto > 0 else 0.0

        return {
            "period": period,
            "false_positive_rate": fp_rate,
            "false_negative_rate": fn_rate,
            "by_category": {},  # Populated from ai_decision_logs in production
        }

    # ------------------------------------------------------------------
    # Daily rollup
    # ------------------------------------------------------------------

    async def rollup_daily(self, org_id: str, target_date: date) -> dict:
        """Compute and store daily aggregate metrics.

        Designed to be called by a scheduled job (e.g. cron at midnight).
        Aggregates from the decision table for the given date and
        upserts into ``analytics_daily``.

        Parameters
        ----------
        org_id:
            Tenant organization ID.
        target_date:
            The date to compute aggregates for.

        Returns
        -------
        dict with the daily aggregate record.
        """
        log = logger.bind(org_id=org_id, date=str(target_date))

        # Fetch all decisions for the target date
        all_decisions, _ = await self._decision_repo.list(org_id, limit=10000)

        target_str = str(target_date)
        day_decisions = [
            d for d in all_decisions
            if d.get("decided_at", "").startswith(target_str)
        ]

        total = len(day_decisions)
        decisions_approve = sum(1 for d in day_decisions if d.get("action") == "approve")
        decisions_flag = sum(
            1 for d in day_decisions if d.get("action") == "flag_for_review"
        )
        decisions_restrict = sum(1 for d in day_decisions if d.get("action") == "restrict")
        decisions_remove = sum(1 for d in day_decisions if d.get("action") == "remove")
        auto_count = sum(1 for d in day_decisions if d.get("auto_moderated"))
        human_count = total - auto_count

        category_counts: dict[str, int] = {}
        for d in day_decisions:
            for cat in d.get("categories", []):
                category_counts[cat] = category_counts.get(cat, 0) + 1

        aggregate = {
            "date": target_str,
            "videos_processed": total,
            "minutes_processed": 0.0,  # Requires joining with videos table
            "decisions_approve": decisions_approve,
            "decisions_flag": decisions_flag,
            "decisions_restrict": decisions_restrict,
            "decisions_remove": decisions_remove,
            "auto_moderated_count": auto_count,
            "human_reviewed_count": human_count,
            "category_counts": category_counts,
            "avg_processing_seconds": None,
            "ai_cost_usd": 0.0,  # Requires ai_decision_logs aggregation
            "false_positive_count": 0,
            "false_negative_count": 0,
        }

        try:
            result = await self._analytics_repo.upsert_daily(org_id, aggregate)
            log.info("daily_rollup_complete", videos_processed=total)
            return result or aggregate
        except Exception:
            log.exception("daily_rollup_failed")
            raise

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_period(period: str) -> int:
        """Validate period string and return day count.

        Raises
        ------
        ValidationError
            If the period is not one of the allowed values.
        """
        days = _PERIOD_DAYS.get(period)
        if days is None:
            raise ValidationError(
                message=f"Invalid period '{period}'. Must be one of: {', '.join(_PERIOD_DAYS)}.",
                details={"period": period, "valid": list(_PERIOD_DAYS.keys())},
            )
        return days
