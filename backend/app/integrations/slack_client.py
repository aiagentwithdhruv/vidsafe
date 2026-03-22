"""Slack webhook integration for VidSafe.

Sends formatted alerts for moderation events and system warnings
via Slack incoming webhooks.
"""

from __future__ import annotations

import httpx
import structlog

from app.core.config import get_settings

logger = structlog.get_logger(__name__)

_SEVERITY_EMOJI = {
    "info": ":information_source:",
    "warning": ":warning:",
    "error": ":x:",
    "critical": ":rotating_light:",
}

_SEVERITY_COLOR = {
    "info": "#2196F3",
    "warning": "#FF9800",
    "error": "#F44336",
    "critical": "#B71C1C",
}


async def send_alert(
    message: str,
    severity: str = "warning",
) -> bool:
    """Send a plain-text alert to the configured Slack channel.

    Parameters
    ----------
    message:
        Alert body text.
    severity:
        One of ``info``, ``warning``, ``error``, ``critical``.

    Returns
    -------
    ``True`` if the message was accepted by Slack, ``False`` otherwise.
    """
    settings = get_settings()
    if not settings.slack_webhook_url:
        logger.warning("slack_alert_skipped", reason="no_webhook_url")
        return False

    emoji = _SEVERITY_EMOJI.get(severity, ":warning:")
    color = _SEVERITY_COLOR.get(severity, "#FF9800")

    payload = {
        "attachments": [
            {
                "color": color,
                "blocks": [
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"{emoji} *VidSafe Alert — {severity.upper()}*\n\n{message}",
                        },
                    },
                ],
            }
        ]
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(settings.slack_webhook_url, json=payload)

        if resp.status_code == 200:
            logger.info("slack_alert_sent", severity=severity)
            return True

        logger.warning(
            "slack_alert_failed",
            status=resp.status_code,
            body=resp.text[:200],
        )
        return False

    except Exception:
        logger.exception("slack_alert_error", severity=severity)
        return False


async def send_moderation_alert(
    video_id: str,
    categories: list[str],
    confidence: float,
    dashboard_url: str,
) -> bool:
    """Send a structured moderation alert to Slack.

    Used when a video is flagged with high-confidence detections
    that require immediate attention.

    Parameters
    ----------
    video_id:
        UUID of the flagged video.
    categories:
        List of detected violation categories.
    confidence:
        Overall confidence score (0.0 to 1.0).
    dashboard_url:
        Direct link to the review page for this video.

    Returns
    -------
    ``True`` if Slack accepted the message.
    """
    settings = get_settings()
    if not settings.slack_webhook_url:
        logger.warning("slack_moderation_alert_skipped", reason="no_webhook_url")
        return False

    severity = "critical" if confidence >= 0.9 else "warning"
    color = _SEVERITY_COLOR[severity]
    emoji = _SEVERITY_EMOJI[severity]
    categories_str = ", ".join(categories) if categories else "unknown"

    payload = {
        "attachments": [
            {
                "color": color,
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": f"{emoji} Content Flagged — {severity.upper()}",
                        },
                    },
                    {
                        "type": "section",
                        "fields": [
                            {
                                "type": "mrkdwn",
                                "text": f"*Video ID:*\n`{video_id}`",
                            },
                            {
                                "type": "mrkdwn",
                                "text": f"*Confidence:*\n{confidence:.1%}",
                            },
                            {
                                "type": "mrkdwn",
                                "text": f"*Categories:*\n{categories_str}",
                            },
                        ],
                    },
                    {
                        "type": "actions",
                        "elements": [
                            {
                                "type": "button",
                                "text": {
                                    "type": "plain_text",
                                    "text": "Review in Dashboard",
                                },
                                "url": dashboard_url,
                                "style": "primary",
                            },
                        ],
                    },
                ],
            }
        ]
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(settings.slack_webhook_url, json=payload)

        if resp.status_code == 200:
            logger.info(
                "slack_moderation_alert_sent",
                video_id=video_id,
                categories=categories,
                confidence=confidence,
            )
            return True

        logger.warning(
            "slack_moderation_alert_failed",
            video_id=video_id,
            status=resp.status_code,
            body=resp.text[:200],
        )
        return False

    except Exception:
        logger.exception("slack_moderation_alert_error", video_id=video_id)
        return False
