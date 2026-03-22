"""Redis integration for VidSafe.

Provides connection caching, job-queue helpers, a thin cache layer, and
sliding-window rate limiting — all async.
"""

from __future__ import annotations

import json
import time
import uuid

import structlog
from redis.asyncio import Redis

from app.core.config import get_settings

logger = structlog.get_logger(__name__)

_redis: Redis | None = None


async def get_redis() -> Redis:
    """Return a cached async Redis connection.

    Creates the connection on first call and reuses it afterwards.
    """
    global _redis  # noqa: PLW0603
    if _redis is None:
        settings = get_settings()
        _redis = Redis.from_url(
            settings.redis_url,
            decode_responses=True,
        )
        logger.info("redis_client_initialized", url=settings.redis_url)
    return _redis


# ---------------------------------------------------------------------------
# Job queue helpers
# ---------------------------------------------------------------------------

async def enqueue_job(
    queue_name: str,
    job_type: str,
    data: dict,
) -> str:
    """Push a job onto *queue_name* and return its job ID.

    Jobs are stored as JSON in a Redis list (LPUSH) and a companion
    hash keeps per-job metadata so callers can poll status.
    """
    redis = await get_redis()
    job_id = str(uuid.uuid4())

    payload = {
        "job_id": job_id,
        "job_type": job_type,
        "data": data,
        "status": "queued",
        "created_at": time.time(),
    }

    try:
        pipe = redis.pipeline()
        pipe.lpush(f"queue:{queue_name}", json.dumps(payload))
        pipe.hset(f"job:{job_id}", mapping={
            "status": "queued",
            "job_type": job_type,
            "queue": queue_name,
            "created_at": str(time.time()),
        })
        await pipe.execute()

        logger.info(
            "job_enqueued",
            job_id=job_id,
            queue=queue_name,
            job_type=job_type,
        )
    except Exception:
        logger.exception("job_enqueue_failed", queue=queue_name, job_type=job_type)
        raise

    return job_id


async def get_job_status(job_id: str) -> dict:
    """Return the status hash for *job_id*, or an ``unknown`` stub."""
    redis = await get_redis()
    try:
        data = await redis.hgetall(f"job:{job_id}")
        if not data:
            return {"job_id": job_id, "status": "unknown"}
        return {"job_id": job_id, **data}
    except Exception:
        logger.exception("job_status_failed", job_id=job_id)
        return {"job_id": job_id, "status": "error"}


async def get_queue_depth(queue_name: str) -> int:
    """Return the number of pending jobs in *queue_name*."""
    redis = await get_redis()
    try:
        return await redis.llen(f"queue:{queue_name}")
    except Exception:
        logger.exception("queue_depth_failed", queue=queue_name)
        return 0


# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------

async def cache_get(key: str) -> str | None:
    """Get a cached value by *key*. Returns ``None`` on miss or error."""
    redis = await get_redis()
    try:
        return await redis.get(f"cache:{key}")
    except Exception:
        logger.exception("cache_get_failed", key=key)
        return None


async def cache_set(key: str, value: str, ttl: int = 300) -> None:
    """Set *key* to *value* with *ttl* seconds expiration."""
    redis = await get_redis()
    try:
        await redis.set(f"cache:{key}", value, ex=ttl)
    except Exception:
        logger.exception("cache_set_failed", key=key)


async def cache_delete(key: str) -> None:
    """Delete a cached *key*."""
    redis = await get_redis()
    try:
        await redis.delete(f"cache:{key}")
    except Exception:
        logger.exception("cache_delete_failed", key=key)


# ---------------------------------------------------------------------------
# Rate limiting (sliding window counter)
# ---------------------------------------------------------------------------

async def check_rate_limit(
    key: str,
    limit: int,
    window: int = 60,
) -> bool:
    """Return ``True`` if the request is **allowed** under the rate limit.

    Uses a sliding-window counter backed by a Redis sorted set.
    *key* — a caller-chosen identifier (e.g. ``org:{id}:upload``).
    *limit* — max allowed requests in *window* seconds.
    """
    redis = await get_redis()
    rk = f"ratelimit:{key}"
    now = time.time()
    window_start = now - window

    try:
        pipe = redis.pipeline()
        pipe.zremrangebyscore(rk, "-inf", window_start)
        pipe.zcard(rk)
        pipe.zadd(rk, {str(uuid.uuid4()): now})
        pipe.expire(rk, window)
        results = await pipe.execute()

        current_count: int = results[1]
        allowed = current_count < limit

        if not allowed:
            logger.warning(
                "rate_limit_exceeded",
                key=key,
                limit=limit,
                window=window,
                current=current_count,
            )
        return allowed
    except Exception:
        logger.exception("rate_limit_check_failed", key=key)
        # Fail open — allow request if Redis is unavailable
        return True
