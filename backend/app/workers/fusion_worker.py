"""
VidSafe — Signal fusion worker.

Handles the 'fuse_signals' job type:
1. Load visual + audio results from Redis.
2. Run deterministic signal fusion algorithm.
3. Apply the organization's active moderation policy.
4. Store the moderation decision.
5. Update video status to 'decided'.
6. Enqueue webhook delivery if a callback_url is present.
"""

from __future__ import annotations

import json
import uuid

import structlog
from redis import Redis

from app.core.config import get_settings

logger = structlog.get_logger("vidsafe.worker.fusion")

# ── Category weights for fusion scoring ─────────────────────────────
CATEGORY_WEIGHTS: dict[str, float] = {
    "violence": 1.0,
    "nudity": 1.0,
    "hate_speech": 0.9,
    "self_harm": 1.0,
    "weapons": 0.8,
    "spam": 0.5,
}


def process_fusion(job: dict) -> None:
    """Process a signal fusion job synchronously.

    Expected job payload::

        {
            "job_id": "...",
            "type": "fuse_signals",
            "data": {
                "video_id": "vid_...",
                "org_id": "org_...",
                "callback_url": "https://..." | null
            }
        }
    """
    settings = get_settings()
    data = job.get("data", {})
    video_id: str = data["video_id"]
    org_id: str = data["org_id"]
    callback_url: str | None = data.get("callback_url")

    log = logger.bind(video_id=video_id, org_id=org_id, job_id=job.get("job_id"))
    log.info("fusion_started")

    redis = Redis.from_url(settings.redis_url, decode_responses=True)

    # ── 1. Load visual + audio results ──────────────────────────────
    visual_raw = redis.get(f"vidsafe:results:visual:{video_id}")
    audio_raw = redis.get(f"vidsafe:results:audio:{video_id}")

    visual: dict = json.loads(visual_raw) if visual_raw else {}
    audio: dict = json.loads(audio_raw) if audio_raw else {}

    # ── 2. Run fusion algorithm ─────────────────────────────────────
    fused = _fuse_signals(visual, audio, log)

    # ── 3. Apply policy thresholds ──────────────────────────────────
    # Load active policy from Redis cache (set by policy_service)
    policy_raw = redis.get(f"vidsafe:policy:active:{org_id}")
    policy: dict = json.loads(policy_raw) if policy_raw else _default_policy()

    decision = _apply_policy(fused, policy, settings.auto_moderate_threshold, log)

    # ── 4. Store fusion results + decision ──────────────────────────
    fusion_result = {
        "video_id": video_id,
        "org_id": org_id,
        "fused_scores": fused["category_scores"],
        "combined_confidence": fused["combined_confidence"],
        "decision": decision,
        "policy_version": policy.get("version", "default"),
    }

    redis.set(
        f"vidsafe:results:fusion:{video_id}",
        json.dumps(fusion_result),
        ex=3600,
    )

    # ── 5. Enqueue webhook if callback_url present ──────────────────
    if callback_url and decision.get("action") != "pending":
        webhook_job = {
            "job_id": str(uuid.uuid4()),
            "type": "deliver_webhook",
            "data": {
                "video_id": video_id,
                "org_id": org_id,
                "callback_url": callback_url,
                "event": "video.decision_made",
                "payload": {
                    "video_id": video_id,
                    "decision": decision,
                },
            },
        }
        redis.lpush("vidsafe:jobs", json.dumps(webhook_job))
        log.info("webhook_delivery_enqueued", callback_url=callback_url[:80])

    # Enqueue to review queue if flagged
    if decision.get("action") == "flag_for_review":
        redis.lpush(
            f"vidsafe:review_queue:{org_id}",
            json.dumps({"video_id": video_id, "decision": decision}),
        )

    log.info(
        "fusion_completed",
        action=decision.get("action"),
        confidence=decision.get("confidence"),
        categories=decision.get("categories", []),
        auto_moderated=decision.get("auto_moderated", False),
    )


# ── Fusion algorithm ──────────────────────────────────────────────────


def _fuse_signals(visual: dict, audio: dict, log) -> dict:
    """Combine visual and audio signals into per-category scores.

    Uses a weighted max-of-evidence approach:
    - Visual detections contribute category scores based on detection confidence.
    - Audio toxicity segments contribute based on toxicity_score.
    - The combined confidence is the weighted average of the top signals.
    """
    category_scores: dict[str, float] = {}

    # Visual signals
    for detection in visual.get("object_detections", []):
        label = detection.get("label", "").lower()
        confidence = detection.get("confidence", 0.0)
        category = _label_to_category(label)
        if category:
            current = category_scores.get(category, 0.0)
            category_scores[category] = max(current, confidence)

    # NSFW from visual
    nsfw_score = visual.get("nsfw_score", 0.0)
    if nsfw_score > category_scores.get("nudity", 0.0):
        category_scores["nudity"] = nsfw_score

    # Audio toxicity signals
    for segment in audio.get("toxicity_segments", []):
        for cat in segment.get("categories", []):
            score = segment.get("toxicity_score", 0.0)
            current = category_scores.get(cat, 0.0)
            category_scores[cat] = max(current, score)

    # Overall audio toxicity
    overall_audio = audio.get("overall_toxicity", 0.0)
    if overall_audio > 0.5:
        if overall_audio > category_scores.get("hate_speech", 0.0):
            category_scores.setdefault("hate_speech", overall_audio)

    # Combined confidence: weighted average of top signals
    if category_scores:
        weighted_sum = sum(
            score * CATEGORY_WEIGHTS.get(cat, 0.5)
            for cat, score in category_scores.items()
        )
        weight_total = sum(
            CATEGORY_WEIGHTS.get(cat, 0.5) for cat in category_scores
        )
        combined = weighted_sum / weight_total if weight_total > 0 else 0.0
    else:
        combined = 0.0

    return {
        "category_scores": category_scores,
        "combined_confidence": round(combined, 4),
    }


def _label_to_category(label: str) -> str | None:
    """Map a YOLO detection label to a moderation category."""
    mapping: dict[str, str] = {
        "knife": "weapons",
        "gun": "weapons",
        "pistol": "weapons",
        "rifle": "weapons",
        "weapon": "weapons",
        "blood": "violence",
        "fight": "violence",
        "explosion": "violence",
        "fire": "violence",
        "gore": "violence",
        "nudity": "nudity",
        "nsfw": "nudity",
    }
    return mapping.get(label)


def _default_policy() -> dict:
    """Default moderation policy when none is configured."""
    return {
        "version": "default",
        "thresholds": {
            "nudity": 0.80,
            "violence": 0.60,
            "hate_speech": 0.70,
            "spam": 0.90,
            "self_harm": 0.50,
            "weapons": 0.70,
        },
        "auto_moderate_confidence": 0.95,
        "keyword_blocklist": [],
        "keyword_allowlist": [],
        "enabled_categories": [
            "nudity", "violence", "hate_speech", "spam", "self_harm", "weapons"
        ],
    }


def _apply_policy(
    fused: dict,
    policy: dict,
    auto_threshold: float,
    log,
) -> dict:
    """Apply moderation policy to fused signals.

    Returns a decision dict with action, confidence, categories, reasoning.
    """
    category_scores = fused["category_scores"]
    thresholds = policy.get("thresholds", {})
    enabled = set(policy.get("enabled_categories", thresholds.keys()))
    auto_confidence = policy.get("auto_moderate_confidence", auto_threshold)

    flagged_categories: list[str] = []
    max_severity: float = 0.0
    reasoning_parts: list[str] = []

    for category, score in category_scores.items():
        if category not in enabled:
            continue
        threshold = thresholds.get(category, 0.70)
        if score >= threshold:
            flagged_categories.append(category)
            max_severity = max(max_severity, score)
            reasoning_parts.append(f"{category}: {score:.2f} >= {threshold:.2f}")

    if not flagged_categories:
        return {
            "action": "approve",
            "confidence": round(1.0 - fused["combined_confidence"], 4),
            "categories": [],
            "auto_moderated": True,
            "reasoning": "No categories exceeded thresholds.",
        }

    # High confidence -> auto-moderate (remove/restrict)
    if max_severity >= auto_confidence:
        return {
            "action": "remove",
            "confidence": round(max_severity, 4),
            "categories": flagged_categories,
            "auto_moderated": True,
            "reasoning": "; ".join(reasoning_parts),
        }

    # Borderline -> flag for human review
    return {
        "action": "flag_for_review",
        "confidence": round(max_severity, 4),
        "categories": flagged_categories,
        "auto_moderated": False,
        "reasoning": "; ".join(reasoning_parts),
    }
