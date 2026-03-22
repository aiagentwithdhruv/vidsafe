"""
VidSafe — Webhook delivery worker.

Handles the 'deliver_webhook' job type:
1. Build signed HTTP POST payload.
2. Send to callback_url.
3. Retry on failure (3 attempts with exponential backoff).
4. Log delivery status.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import datetime, timezone

import structlog

from app.core.config import get_settings

logger = structlog.get_logger("vidsafe.worker.webhook")

MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 2  # 2s, 4s, 8s


def process_webhook(job: dict) -> None:
    """Process a webhook delivery job synchronously.

    Expected job payload::

        {
            "job_id": "...",
            "type": "deliver_webhook",
            "data": {
                "video_id": "vid_...",
                "org_id": "org_...",
                "callback_url": "https://...",
                "event": "video.decision_made",
                "payload": { ... },
                "webhook_secret": "whsec_..."  (optional)
            }
        }
    """
    data = job.get("data", {})
    video_id: str = data.get("video_id", "")
    callback_url: str = data["callback_url"]
    event: str = data.get("event", "video.decision_made")
    payload: dict = data.get("payload", {})
    webhook_secret: str = data.get("webhook_secret", "")

    log = logger.bind(
        video_id=video_id,
        callback_url=callback_url[:80],
        event=event,
        job_id=job.get("job_id"),
    )
    log.info("webhook_delivery_started")

    # Build the event envelope
    envelope = {
        "event": event,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": payload,
    }

    body = json.dumps(envelope, default=str)

    # Compute HMAC signature
    signature = _compute_signature(body, webhook_secret)

    headers = {
        "Content-Type": "application/json",
        "User-Agent": "VidSafe-Webhook/1.0",
        "X-VidSafe-Event": event,
        "X-VidSafe-Signature": signature,
        "X-VidSafe-Delivery": job.get("job_id", ""),
    }

    # Attempt delivery with retries
    last_error: str = ""
    last_status: int | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            status, response_body = _send_request(callback_url, body, headers)
            last_status = status

            if 200 <= status < 300:
                log.info(
                    "webhook_delivered",
                    attempt=attempt,
                    status=status,
                )
                return

            last_error = f"HTTP {status}: {response_body[:200]}"
            log.warning(
                "webhook_delivery_non_2xx",
                attempt=attempt,
                status=status,
                response=response_body[:200],
            )

        except Exception as exc:
            last_error = str(exc)
            log.warning(
                "webhook_delivery_error",
                attempt=attempt,
                error=str(exc),
            )

        # Backoff before retry
        if attempt < MAX_RETRIES:
            backoff = BACKOFF_BASE_SECONDS ** attempt
            log.info("webhook_retry_backoff", seconds=backoff, next_attempt=attempt + 1)
            time.sleep(backoff)

    log.error(
        "webhook_delivery_failed_all_retries",
        retries=MAX_RETRIES,
        last_status=last_status,
        last_error=last_error,
    )


# ── Internal helpers ──────────────────────────────────────────────────


def _compute_signature(body: str, secret: str) -> str:
    """Compute HMAC-SHA256 signature for the webhook payload."""
    if not secret:
        return "unsigned"

    return "sha256=" + hmac.new(
        secret.encode(),
        body.encode(),
        hashlib.sha256,
    ).hexdigest()


def _send_request(url: str, body: str, headers: dict) -> tuple[int, str]:
    """Send an HTTP POST request. Returns (status_code, response_body).

    Uses urllib to avoid adding httpx/requests as a worker dependency.
    For production, consider using httpx with timeout configuration.
    """
    import urllib.request
    import urllib.error

    req = urllib.request.Request(
        url,
        data=body.encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        response_body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return exc.code, response_body
    except urllib.error.URLError as exc:
        raise ConnectionError(f"URL error: {exc.reason}") from exc
