"""
VidSafe — Visual analysis worker.

Handles the 'analyze_visual' job type:
1. Load frames from S3 (or local path).
2. Run YOLO object detection.
3. Run NSFW classification.
4. Run face detection (MediaPipe).
5. Run OCR (PaddleOCR).
6. Store visual analysis results.
7. Check if audio analysis is also done; if so, enqueue fusion.
"""

from __future__ import annotations

import json
import os
import tempfile
import uuid

import structlog
from redis import Redis

from app.core.config import get_settings

logger = structlog.get_logger("vidsafe.worker.visual")


def process_visual(job: dict) -> None:
    """Process a visual analysis job synchronously.

    Expected job payload::

        {
            "job_id": "...",
            "type": "analyze_visual",
            "data": {
                "video_id": "vid_...",
                "org_id": "org_...",
                "frames_s3_prefix": "org_id/vid_id/frames",
                "frame_count": 120,
                "analysis_config": { "enable_ocr": true, "enable_face_detection": true }
            }
        }
    """
    settings = get_settings()
    data = job.get("data", {})
    video_id: str = data["video_id"]
    org_id: str = data["org_id"]
    frames_s3_prefix: str = data.get("frames_s3_prefix", "")
    frame_count: int = data.get("frame_count", 0)
    config = data.get("analysis_config", {})

    log = logger.bind(video_id=video_id, org_id=org_id, job_id=job.get("job_id"))
    log.info("visual_analysis_started", frame_count=frame_count)

    redis = Redis.from_url(settings.redis_url, decode_responses=True)

    with tempfile.TemporaryDirectory(prefix=f"vidsafe_visual_{video_id}_") as work_dir:
        # ── 1. Download frames from S3 ──────────────────────────────
        frames_dir = os.path.join(work_dir, "frames")
        os.makedirs(frames_dir, exist_ok=True)
        _download_frames(frames_s3_prefix, frames_dir, settings, log)

        frame_files = sorted(
            f for f in os.listdir(frames_dir) if f.endswith((".png", ".jpg"))
        )
        log.info("frames_loaded", count=len(frame_files))

        # ── 2. Run detections ───────────────────────────────────────
        detections: list[dict] = []
        nsfw_scores: list[float] = []
        face_counts: list[int] = []
        ocr_texts: list[str] = []

        for idx, frame_file in enumerate(frame_files):
            frame_path = os.path.join(frames_dir, frame_file)
            timestamp_ms = _frame_index_to_ms(idx, config.get("frame_rate", 5))

            # YOLO object detection
            frame_detections = _run_yolo(frame_path, idx, timestamp_ms, log)
            detections.extend(frame_detections)

            # NSFW classification
            nsfw_score = _run_nsfw(frame_path, log)
            nsfw_scores.append(nsfw_score)

            # Face detection
            if config.get("enable_face_detection", True):
                face_count = _run_face_detection(frame_path, log)
                face_counts.append(face_count)

            # OCR
            if config.get("enable_ocr", True):
                texts = _run_ocr(frame_path, log)
                ocr_texts.extend(texts)

        # ── 3. Aggregate results ────────────────────────────────────
        results = {
            "video_id": video_id,
            "org_id": org_id,
            "object_detections": detections,
            "nsfw_score": max(nsfw_scores) if nsfw_scores else 0.0,
            "face_count_max": max(face_counts) if face_counts else 0,
            "ocr_text": list(set(ocr_texts)),
            "frame_count_analyzed": len(frame_files),
        }

        # Store results in Redis (services will persist to DB)
        redis.set(
            f"vidsafe:results:visual:{video_id}",
            json.dumps(results),
            ex=3600,  # 1 hour TTL
        )

        # ── 4. Mark visual as complete, check if audio is done ──────
        redis.set(f"vidsafe:stage:{video_id}:visual", "complete", ex=3600)

        audio_status = redis.get(f"vidsafe:stage:{video_id}:audio")
        if audio_status == "complete":
            _enqueue_fusion(video_id, org_id, data, redis, log)

        log.info(
            "visual_analysis_completed",
            detections=len(detections),
            nsfw_max=results["nsfw_score"],
            face_max=results["face_count_max"],
            ocr_items=len(results["ocr_text"]),
        )


# ── Internal helpers ──────────────────────────────────────────────────


def _frame_index_to_ms(index: int, fps: int) -> int:
    """Convert frame index to milliseconds given the extraction FPS."""
    return int((index / max(fps, 1)) * 1000)


def _download_frames(s3_prefix: str, local_dir: str, settings, log) -> None:
    """Download all frames from S3 prefix to local directory."""
    import boto3

    s3 = boto3.client(
        "s3",
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        region_name=settings.aws_region,
        **(
            {"endpoint_url": settings.s3_endpoint_url}
            if settings.s3_endpoint_url
            else {}
        ),
    )

    bucket = settings.aws_s3_bucket_frames
    paginator = s3.get_paginator("list_objects_v2")

    for page in paginator.paginate(Bucket=bucket, Prefix=s3_prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            filename = os.path.basename(key)
            if filename.endswith((".png", ".jpg")):
                local_path = os.path.join(local_dir, filename)
                s3.download_file(bucket, key, local_path)

    log.info("frames_downloaded_from_s3", prefix=s3_prefix)


def _run_yolo(frame_path: str, frame_index: int, timestamp_ms: int, log) -> list[dict]:
    """Run YOLO v8 object detection on a single frame.

    Returns a list of detection dicts. Falls back to empty list if
    the model is not available (allows dev without GPU).
    """
    try:
        from app.ml.yolo_detector import detect_objects

        return detect_objects(frame_path, frame_index, timestamp_ms)
    except ImportError:
        log.debug("yolo_not_available", frame_index=frame_index)
        return []
    except Exception:
        log.exception("yolo_detection_error", frame_index=frame_index)
        return []


def _run_nsfw(frame_path: str, log) -> float:
    """Run NSFW classification on a frame. Returns score 0-1."""
    try:
        from app.ml.nsfw_classifier import classify_nsfw

        return classify_nsfw(frame_path)
    except ImportError:
        return 0.0
    except Exception:
        log.exception("nsfw_classification_error")
        return 0.0


def _run_face_detection(frame_path: str, log) -> int:
    """Run face detection. Returns count of faces detected."""
    try:
        from app.ml.face_detector import detect_faces

        return detect_faces(frame_path)
    except ImportError:
        return 0
    except Exception:
        log.exception("face_detection_error")
        return 0


def _run_ocr(frame_path: str, log) -> list[str]:
    """Run OCR on a frame. Returns list of detected text strings."""
    try:
        from app.ml.ocr_extractor import extract_text

        return extract_text(frame_path)
    except ImportError:
        return []
    except Exception:
        log.exception("ocr_extraction_error")
        return []


def _enqueue_fusion(
    video_id: str, org_id: str, data: dict, redis: Redis, log
) -> None:
    """Enqueue the signal fusion job now that both visual + audio are done."""
    fusion_job = {
        "job_id": str(uuid.uuid4()),
        "type": "fuse_signals",
        "data": {
            "video_id": video_id,
            "org_id": org_id,
            "callback_url": data.get("callback_url"),
        },
    }
    redis.lpush("vidsafe:jobs", json.dumps(fusion_job))
    log.info("fusion_job_enqueued", video_id=video_id)
