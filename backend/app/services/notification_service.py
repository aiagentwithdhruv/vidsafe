"""Notification service.

Sends critical content alerts via Slack, queue depth warnings, and
daily digest summaries. Alert configuration is loaded per-organization
from the ``alert_configs`` table.
"""

from __future__ import annotations

from datetime import date, timedelta

import structlog

from app.core.config import get_settings
from app.integrations.slack_client import send_alert, send_moderation_alert
from app.repositories.analytics_repo import AnalyticsRepo

logger = structlog.get_logger(__name__)


class NotificationService:
    """Sends alerts and digest notifications for moderation events."""

    def __init__(
        self,
        analytics_repo: AnalyticsRepo | None = None,
    ) -> None:
        self._analytics_repo = analytics_repo or AnalyticsRepo()

    # ------------------------------------------------------------------
    # Critical alert
    # ------------------------------------------------------------------

    async def send_critical_alert(
        self,
        org_id: str,
        video_id: str,
        categories: list[str],
        confidence: float,
    ) -> bool:
        """Send an immediate Slack alert for critical content detection.

        Triggered when high-severity content (e.g. violence, CSAM,
        weapons) is detected with high confidence.

        Parameters
        ----------
        org_id:
            Tenant organization ID.
        video_id:
            UUID of the flagged video.
        categories:
            List of flagged violation categories.
        confidence:
            Combined confidence score (0.0 to 1.0).

        Returns
        -------
        ``True`` if the alert was delivered to Slack successfully.
        """
        log = logger.bind(org_id=org_id, video_id=video_id)

        settings = get_settings()
        dashboard_url = f"{settings.frontend_url}/dashboard/reviews?video={video_id}"

        try:
            success = await send_moderation_alert(
                video_id=video_id,
                categories=categories,
                confidence=confidence,
                dashboard_url=dashboard_url,
            )
        except Exception:
            log.exception("critical_alert_delivery_failed")
            return False

        log.info(
            "critical_alert_sent",
            categories=categories,
            confidence=confidence,
            success=success,
        )
        return success

    # ------------------------------------------------------------------
    # Queue alert
    # ------------------------------------------------------------------

    async def send_queue_alert(
        self,
        org_id: str,
        queue_depth: int,
    ) -> bool:
        """Alert when the review queue exceeds a threshold.

        Typically called by a periodic health check or after a new
        item is added to the review queue.

        Parameters
        ----------
        org_id:
            Tenant organization ID.
        queue_depth:
            Current number of pending review items.

        Returns
        -------
        ``True`` if the alert was delivered.
        """
        log = logger.bind(org_id=org_id, queue_depth=queue_depth)

        message = (
            f"*Review Queue Alert*\n\n"
            f"The moderation review queue for org `{org_id}` "
            f"has *{queue_depth}* pending items.\n"
            f"Immediate moderator attention may be required."
        )

        try:
            success = await send_alert(message, severity="warning")
        except Exception:
            log.exception("queue_alert_delivery_failed")
            return False

        log.info("queue_alert_sent", success=success)
        return success

    # ------------------------------------------------------------------
    # Daily digest
    # ------------------------------------------------------------------

    async def send_daily_digest(self, org_id: str) -> bool:
        """Send a daily moderation summary via Slack.

        Aggregates yesterday's metrics from ``analytics_daily`` and
        formats a Slack message with key statistics.

        Parameters
        ----------
        org_id:
            Tenant organization ID.

        Returns
        -------
        ``True`` if the digest was delivered.
        """
        log = logger.bind(org_id=org_id)

        yesterday = date.today() - timedelta(days=1)
        yesterday_str = str(yesterday)

        try:
            rows = await self._analytics_repo.get_range(
                org_id, yesterday_str, yesterday_str
            )
        except Exception:
            log.exception("daily_digest_data_fetch_failed")
            return False

        if not rows:
            log.info("daily_digest_no_data")
            return True  # No data is not an error

        row = rows[0]
        total_videos = row.get("videos_processed", 0)
        total_minutes = row.get("minutes_processed", 0.0)
        approved = row.get("decisions_approve", 0)
        flagged = row.get("decisions_flag", 0)
        restricted = row.get("decisions_restrict", 0)
        removed = row.get("decisions_remove", 0)
        auto_count = row.get("auto_moderated_count", 0)
        human_count = row.get("human_reviewed_count", 0)
        cost = row.get("ai_cost_usd", 0.0)

        total_decided = auto_count + human_count
        auto_pct = (
            round(auto_count / total_decided * 100, 1)
            if total_decided > 0 else 0.0
        )

        # Build category breakdown string
        cats = row.get("category_counts", {})
        cat_lines = ""
        if isinstance(cats, dict) and cats:
            sorted_cats = sorted(cats.items(), key=lambda x: x[1], reverse=True)
            cat_lines = "\n".join(
                f"  - {cat}: {count}" for cat, count in sorted_cats[:10]
            )

        message = (
            f"*VidSafe Daily Digest* -- {yesterday_str}\n\n"
            f"*Videos processed:* {total_videos} "
            f"({round(total_minutes, 1)} minutes)\n"
            f"*Decisions:* {approved} approved, {flagged} flagged, "
            f"{restricted} restricted, {removed} removed\n"
            f"*Auto-moderated:* {auto_pct}%\n"
            f"*AI cost:* ${cost:.4f}\n"
        )

        if cat_lines:
            message += f"\n*Top categories:*\n{cat_lines}\n"

        if human_count > 0:
            message += f"\n*Human reviews:* {human_count}"

        try:
            success = await send_alert(message, severity="info")
        except Exception:
            log.exception("daily_digest_delivery_failed")
            return False

        log.info(
            "daily_digest_sent",
            videos=total_videos,
            success=success,
        )
        return success
