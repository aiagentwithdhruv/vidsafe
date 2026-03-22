"""Webhook delivery service.

Finds matching webhook endpoints for events, signs payloads with
HMAC-SHA256, delivers via HTTP POST with exponential backoff retries,
and logs all delivery attempts.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time

import httpx
import structlog

from app.repositories.webhook_repo import WebhookRepo

logger = structlog.get_logger(__name__)

# Maximum delivery attempts before marking the endpoint as failing
_MAX_ATTEMPTS = 3

# Base delay in seconds for exponential backoff between retries
_RETRY_BASE_SECONDS = 2


class WebhookService:
    """Delivers webhook events to subscriber endpoints."""

    def __init__(
        self,
        webhook_repo: WebhookRepo | None = None,
    ) -> None:
        self._repo = webhook_repo or WebhookRepo()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def deliver_event(
        self,
        org_id: str,
        event: str,
        payload: dict,
    ) -> int:
        """Find matching webhooks for *event* and deliver asynchronously.

        Parameters
        ----------
        org_id:
            Tenant organization ID.
        event:
            Event type (e.g. ``"video.decision_made"``).
        payload:
            Event payload to deliver.

        Returns
        -------
        Number of successful deliveries.
        """
        log = logger.bind(org_id=org_id, event=event)

        endpoints = await self._repo.get_active_webhooks_for_event(org_id, event)
        if not endpoints:
            log.debug("webhook_no_matching_endpoints")
            return 0

        # Deliver to all endpoints concurrently
        tasks = [
            self._deliver_to_endpoint(
                endpoint=ep,
                org_id=org_id,
                event=event,
                payload=payload,
            )
            for ep in endpoints
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        success_count = sum(1 for r in results if r is True)

        log.info(
            "webhook_event_delivered",
            endpoints_total=len(endpoints),
            success_count=success_count,
        )
        return success_count

    @staticmethod
    def sign_payload(secret: str, payload: dict) -> str:
        """Generate HMAC-SHA256 signature for a webhook payload.

        Parameters
        ----------
        secret:
            The webhook endpoint's signing secret.
        payload:
            The payload dict to sign.

        Returns
        -------
        Hex-encoded HMAC-SHA256 digest.
        """
        payload_bytes = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        return hmac.new(
            secret.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()

    async def send_webhook(
        self,
        endpoint: str,
        payload: dict,
        signature: str,
        event: str = "unknown",
    ) -> bool:
        """Send a single webhook POST with retries.

        This is the low-level send method. Prefer ``deliver_event`` for
        normal event delivery which handles endpoint lookup and logging.

        Parameters
        ----------
        endpoint:
            The URL to POST to.
        payload:
            The JSON payload body.
        signature:
            Pre-computed HMAC-SHA256 signature.
        event:
            Event type for the header.

        Returns
        -------
        ``True`` if any attempt succeeded, ``False`` otherwise.
        """
        body = self._build_body(event, payload)

        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        endpoint,
                        json=body,
                        headers=self._build_headers(signature, event),
                    )

                if 200 <= response.status_code < 300:
                    return True

                logger.warning(
                    "webhook_send_failed",
                    url=endpoint,
                    status=response.status_code,
                    attempt=attempt,
                )

            except httpx.TimeoutException:
                logger.warning("webhook_timeout", url=endpoint, attempt=attempt)
            except Exception:
                logger.exception("webhook_send_error", url=endpoint, attempt=attempt)

            if attempt < _MAX_ATTEMPTS:
                await asyncio.sleep(_RETRY_BASE_SECONDS ** attempt)

        return False

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    async def _deliver_to_endpoint(
        self,
        endpoint: dict,
        org_id: str,
        event: str,
        payload: dict,
    ) -> bool:
        """Deliver to a single endpoint with retries and delivery logging.

        Parameters
        ----------
        endpoint:
            Webhook endpoint record from the database.
        org_id:
            Tenant organization ID.
        event:
            Event type string.
        payload:
            Event payload.

        Returns
        -------
        ``True`` if delivery succeeded on any attempt.
        """
        endpoint_id = endpoint["id"]
        url = endpoint["url"]
        secret = endpoint.get("secret", "")
        video_id = payload.get("video_id")
        log = logger.bind(
            endpoint_id=endpoint_id,
            url=url,
            event=event,
        )

        signature = self.sign_payload(secret, payload)
        body = self._build_body(event, payload)

        for attempt in range(1, _MAX_ATTEMPTS + 1):
            response_status: int | None = None
            response_body: str | None = None
            success = False

            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        url,
                        json=body,
                        headers=self._build_headers(signature, event),
                    )

                response_status = response.status_code
                success = 200 <= response.status_code < 300

                if not success:
                    response_body = response.text[:500]

            except httpx.TimeoutException:
                log.warning("webhook_timeout", attempt=attempt)
            except Exception:
                log.exception("webhook_delivery_error", attempt=attempt)

            # Log the delivery attempt
            try:
                await self._repo.create_delivery({
                    "organization_id": org_id,
                    "webhook_id": endpoint_id,
                    "video_id": video_id,
                    "event": event,
                    "payload": body,
                    "response_status": response_status,
                    "response_body": response_body,
                    "attempt": attempt,
                    "success": success,
                })
            except Exception:
                log.exception("webhook_delivery_log_failed", attempt=attempt)

            if success:
                log.info("webhook_delivered", attempt=attempt)
                return True

            if attempt < _MAX_ATTEMPTS:
                delay = _RETRY_BASE_SECONDS ** attempt
                log.debug("webhook_retry_scheduled", delay_s=delay, attempt=attempt)
                await asyncio.sleep(delay)

        # All attempts failed -- increment failure counter on endpoint
        try:
            await self._repo.increment_failure(endpoint_id)
        except Exception:
            log.exception("webhook_failure_increment_failed")

        log.error("webhook_all_attempts_exhausted", attempts=_MAX_ATTEMPTS)
        return False

    @staticmethod
    def _build_body(event: str, payload: dict) -> dict:
        """Build the webhook request body envelope."""
        return {
            "event": event,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "data": payload,
        }

    @staticmethod
    def _build_headers(signature: str, event: str) -> dict[str, str]:
        """Build HTTP headers for webhook delivery."""
        return {
            "Content-Type": "application/json",
            "X-VidSafe-Signature": signature,
            "X-VidSafe-Event": event,
            "User-Agent": "VidSafe-Webhook/1.0",
        }
