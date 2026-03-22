"""
VidSafe — Ingestion worker.

Handles the 'ingest' job type:
1. Download video from URL or S3.
2. Extract frames via FFmpeg at configured FPS.
3. Extract audio track.
4. Upload frames + audio to S3.
5. Update video status in DB.
6. Enqueue downstream jobs (analyze_visual, analyze_audio).
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import uuid

import structlog
from redis import Redis

from app.core.config import get_settings

logger = structlog.get_logger("vidsafe.worker.ingestion")


def process_ingestion(job: dict) -> None:
    """Process a video ingestion job synchronously.

    Expected job payload::

        {
            "job_id": "...",
            "type": "ingest",
            "data": {
                "video_id": "vid_...",
                "org_id": "org_...",
                "source_type": "url" | "s3" | "upload",
                "source_url": "https://...",
                "s3_bucket": "...",
                "s3_key": "...",
                "local_path": "/tmp/...",   # for uploads
                "callback_url": "https://...",
                "analysis_config": { "frame_rate": 5, ... }
            }
        }
    """
    settings = get_settings()
    data = job.get("data", {})
    video_id: str = data["video_id"]
    org_id: str = data["org_id"]
    source_type: str = data.get("source_type", "url")

    log = logger.bind(video_id=video_id, org_id=org_id, job_id=job.get("job_id"))
    log.info("ingestion_started", source_type=source_type)

    redis = Redis.from_url(settings.redis_url, decode_responses=True)

    with tempfile.TemporaryDirectory(prefix=f"vidsafe_{video_id}_") as work_dir:
        # ── 1. Download / locate video ──────────────────────────────
        video_path = _download_video(data, work_dir, log)

        # ── 2. Extract frames ───────────────────────────────────────
        frame_rate = data.get("analysis_config", {}).get(
            "frame_rate", settings.frame_extraction_fps
        )
        frames_dir = os.path.join(work_dir, "frames")
        os.makedirs(frames_dir, exist_ok=True)

        frame_count = _extract_frames(video_path, frames_dir, frame_rate, log)
        log.info("frames_extracted", count=frame_count, fps=frame_rate)

        # ── 3. Extract audio ────────────────────────────────────────
        audio_path = os.path.join(work_dir, "audio.wav")
        audio_extracted = _extract_audio(video_path, audio_path, log)

        # ── 4. Get video duration ───────────────────────────────────
        duration = _get_duration(video_path, log)

        # ── 5. Upload frames + audio to S3 ─────────────────────────
        frames_s3_prefix = f"{org_id}/{video_id}/frames"
        audio_s3_key = f"{org_id}/{video_id}/audio.wav"

        _upload_frames_to_s3(frames_dir, frames_s3_prefix, settings, log)

        if audio_extracted:
            _upload_file_to_s3(
                audio_path, settings.aws_s3_bucket_frames, audio_s3_key, settings, log
            )

        # ── 6. Enqueue downstream jobs ─────────────────────────────
        visual_job = {
            "job_id": str(uuid.uuid4()),
            "type": "analyze_visual",
            "data": {
                "video_id": video_id,
                "org_id": org_id,
                "frames_s3_prefix": frames_s3_prefix,
                "frame_count": frame_count,
                "analysis_config": data.get("analysis_config", {}),
            },
        }

        audio_job = {
            "job_id": str(uuid.uuid4()),
            "type": "analyze_audio",
            "data": {
                "video_id": video_id,
                "org_id": org_id,
                "audio_s3_key": audio_s3_key if audio_extracted else None,
                "audio_extracted": audio_extracted,
                "analysis_config": data.get("analysis_config", {}),
            },
        }

        pipe = redis.pipeline()
        pipe.lpush("vidsafe:jobs", json.dumps(visual_job))
        pipe.lpush("vidsafe:jobs", json.dumps(audio_job))
        pipe.execute()

        log.info(
            "ingestion_completed",
            frame_count=frame_count,
            duration_seconds=duration,
            audio_extracted=audio_extracted,
        )


# ── Internal helpers ──────────────────────────────────────────────────


def _download_video(data: dict, work_dir: str, log) -> str:
    """Download or locate the video file. Returns local path."""
    source_type = data.get("source_type", "url")

    if source_type == "upload" and data.get("local_path"):
        log.info("using_local_upload", path=data["local_path"])
        return data["local_path"]

    if source_type == "s3":
        import boto3

        settings = get_settings()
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
        local_path = os.path.join(work_dir, "video.mp4")
        s3.download_file(data["s3_bucket"], data["s3_key"], local_path)
        log.info("downloaded_from_s3", bucket=data["s3_bucket"], key=data["s3_key"])
        return local_path

    # Default: download from URL
    import urllib.request

    url = data.get("source_url") or data.get("url", "")
    local_path = os.path.join(work_dir, "video.mp4")
    urllib.request.urlretrieve(url, local_path)
    log.info("downloaded_from_url", url=url[:100])
    return local_path


def _extract_frames(
    video_path: str, output_dir: str, fps: int, log
) -> int:
    """Extract frames from video at the given FPS using FFmpeg."""
    cmd = [
        "ffmpeg",
        "-i", video_path,
        "-vf", f"fps={fps}",
        "-q:v", "2",
        os.path.join(output_dir, "frame_%06d.png"),
        "-y",
        "-loglevel", "error",
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if result.returncode != 0:
        log.error("ffmpeg_frame_extraction_failed", stderr=result.stderr[:500])
        raise RuntimeError(f"FFmpeg frame extraction failed: {result.stderr[:200]}")

    frame_files = [f for f in os.listdir(output_dir) if f.endswith(".png")]
    return len(frame_files)


def _extract_audio(video_path: str, output_path: str, log) -> bool:
    """Extract audio track as WAV. Returns True if audio was extracted."""
    cmd = [
        "ffmpeg",
        "-i", video_path,
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        output_path,
        "-y",
        "-loglevel", "error",
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        log.warning("ffmpeg_audio_extraction_failed", stderr=result.stderr[:300])
        return False

    return os.path.exists(output_path) and os.path.getsize(output_path) > 0


def _get_duration(video_path: str, log) -> float:
    """Get video duration in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "csv=p=0",
        video_path,
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return float(result.stdout.strip())
    except Exception:
        log.warning("ffprobe_duration_failed")
        return 0.0


def _upload_frames_to_s3(
    frames_dir: str, s3_prefix: str, settings, log
) -> None:
    """Upload all frame PNGs to S3."""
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
    frame_files = sorted(f for f in os.listdir(frames_dir) if f.endswith(".png"))

    for frame_file in frame_files:
        local = os.path.join(frames_dir, frame_file)
        key = f"{s3_prefix}/{frame_file}"
        s3.upload_file(local, bucket, key, ExtraArgs={"ContentType": "image/png"})

    log.info("frames_uploaded_to_s3", count=len(frame_files), prefix=s3_prefix)


def _upload_file_to_s3(
    local_path: str, bucket: str, key: str, settings, log
) -> None:
    """Upload a single file to S3."""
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

    s3.upload_file(local_path, bucket, key)
    log.info("file_uploaded_to_s3", bucket=bucket, key=key)
