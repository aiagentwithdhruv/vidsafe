"""
VidSafe — Worker entry point.

Long-running process that consumes jobs from the Redis queue and
dispatches them to the appropriate handler. Run with:

    python -m app.workers.main
"""

from __future__ import annotations

import json
import signal
import sys
import time
import traceback

import structlog
from redis import Redis

from app.core.config import get_settings

logger = structlog.get_logger("vidsafe.worker")

# Lazy imports — handlers are registered at module level but the heavy
# ML dependencies they pull in are only loaded when a job arrives.
_HANDLER_REGISTRY: dict[str, str] = {
    "ingest": "app.workers.ingestion_worker:process_ingestion",
    "analyze_visual": "app.workers.visual_worker:process_visual",
    "analyze_audio": "app.workers.audio_worker:process_audio",
    "fuse_signals": "app.workers.fusion_worker:process_fusion",
    "deliver_webhook": "app.workers.webhook_worker:process_webhook",
}

_resolved_handlers: dict[str, object] = {}
_shutdown = False

QUEUE_KEY = "vidsafe:jobs"
BLPOP_TIMEOUT = 5  # seconds


def _resolve_handler(dotted_path: str):
    """Import and cache a handler function from a dotted module:function path."""
    if dotted_path in _resolved_handlers:
        return _resolved_handlers[dotted_path]

    module_path, func_name = dotted_path.rsplit(":", 1)
    import importlib

    module = importlib.import_module(module_path)
    handler = getattr(module, func_name)
    _resolved_handlers[dotted_path] = handler
    return handler


def _handle_signal(signum: int, frame) -> None:
    """Graceful shutdown on SIGINT / SIGTERM."""
    global _shutdown  # noqa: PLW0603
    logger.info("worker_shutdown_requested", signal=signum)
    _shutdown = True


def main() -> None:
    """Main worker loop — BLPOP from Redis queue and dispatch."""
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    settings = get_settings()
    redis = Redis.from_url(settings.redis_url, decode_responses=True)

    logger.info(
        "worker_started",
        queue=QUEUE_KEY,
        redis_url=settings.redis_url,
        handlers=list(_HANDLER_REGISTRY.keys()),
    )

    while not _shutdown:
        try:
            result = redis.blpop(QUEUE_KEY, timeout=BLPOP_TIMEOUT)
        except KeyboardInterrupt:
            break
        except Exception:
            logger.exception("worker_redis_blpop_error")
            time.sleep(2)
            continue

        if result is None:
            # Timeout — no jobs available, loop again
            continue

        _queue_name, raw_payload = result

        try:
            job = json.loads(raw_payload)
        except json.JSONDecodeError:
            logger.error("worker_invalid_json", payload=raw_payload[:200])
            continue

        job_id = job.get("job_id", "unknown")
        job_type = job.get("type") or job.get("job_type", "unknown")

        handler_path = _HANDLER_REGISTRY.get(job_type)
        if handler_path is None:
            logger.warning("worker_unknown_job_type", job_type=job_type, job_id=job_id)
            continue

        log = logger.bind(job_id=job_id, job_type=job_type)
        log.info("worker_job_started")

        started_at = time.monotonic()
        try:
            handler = _resolve_handler(handler_path)
            handler(job)

            elapsed_ms = round((time.monotonic() - started_at) * 1000, 2)
            log.info("worker_job_completed", duration_ms=elapsed_ms)

            # Update job status in Redis
            redis.hset(f"job:{job_id}", mapping={"status": "completed"})

        except Exception:
            elapsed_ms = round((time.monotonic() - started_at) * 1000, 2)
            log.error(
                "worker_job_failed",
                duration_ms=elapsed_ms,
                traceback=traceback.format_exc(),
            )
            redis.hset(
                f"job:{job_id}",
                mapping={"status": "failed", "error": traceback.format_exc()[:500]},
            )

    logger.info("worker_stopped")


if __name__ == "__main__":
    main()
