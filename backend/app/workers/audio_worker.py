"""
VidSafe — Audio analysis worker.

Handles the 'analyze_audio' job type:
1. Download audio from S3.
2. Run Whisper transcription.
3. Run toxicity classification via Haiku.
4. Store audio analysis results.
5. Check if visual analysis is done; if so, enqueue fusion.
"""

from __future__ import annotations

import json
import os
import tempfile
import uuid

import structlog
from redis import Redis

from app.core.config import get_settings

logger = structlog.get_logger("vidsafe.worker.audio")


def process_audio(job: dict) -> None:
    """Process an audio analysis job synchronously.

    Expected job payload::

        {
            "job_id": "...",
            "type": "analyze_audio",
            "data": {
                "video_id": "vid_...",
                "org_id": "org_...",
                "audio_s3_key": "org_id/vid_id/audio.wav",
                "audio_extracted": true,
                "analysis_config": { "enable_audio": true }
            }
        }
    """
    settings = get_settings()
    data = job.get("data", {})
    video_id: str = data["video_id"]
    org_id: str = data["org_id"]
    audio_extracted: bool = data.get("audio_extracted", False)
    audio_s3_key: str | None = data.get("audio_s3_key")

    log = logger.bind(video_id=video_id, org_id=org_id, job_id=job.get("job_id"))

    redis = Redis.from_url(settings.redis_url, decode_responses=True)

    # If audio was not extracted or audio analysis is disabled, skip
    if not audio_extracted or not data.get("analysis_config", {}).get(
        "enable_audio", True
    ):
        log.info("audio_analysis_skipped", reason="no_audio_or_disabled")
        results = _empty_results(video_id, org_id)
        redis.set(
            f"vidsafe:results:audio:{video_id}", json.dumps(results), ex=3600
        )
        redis.set(f"vidsafe:stage:{video_id}:audio", "complete", ex=3600)

        # Check if visual is done
        if redis.get(f"vidsafe:stage:{video_id}:visual") == "complete":
            _enqueue_fusion(video_id, org_id, data, redis, log)
        return

    log.info("audio_analysis_started")

    with tempfile.TemporaryDirectory(prefix=f"vidsafe_audio_{video_id}_") as work_dir:
        # ── 1. Download audio from S3 ───────────────────────────────
        audio_path = os.path.join(work_dir, "audio.wav")
        _download_from_s3(audio_s3_key, audio_path, settings, log)

        # ── 2. Run Whisper transcription ────────────────────────────
        transcript, language = _run_whisper(audio_path, settings, log)

        # ── 3. Run toxicity classification on transcript ────────────
        toxicity_segments: list[dict] = []
        overall_toxicity: float = 0.0
        profanity_count: int = 0

        if transcript.strip():
            toxicity_segments, overall_toxicity, profanity_count = _run_toxicity(
                transcript, settings, log
            )

        # ── 4. Store results ────────────────────────────────────────
        results = {
            "video_id": video_id,
            "org_id": org_id,
            "transcript": transcript,
            "language": language,
            "toxicity_segments": toxicity_segments,
            "overall_toxicity": overall_toxicity,
            "profanity_count": profanity_count,
        }

        redis.set(
            f"vidsafe:results:audio:{video_id}", json.dumps(results), ex=3600
        )

        # ── 5. Mark audio as complete, check if visual is done ──────
        redis.set(f"vidsafe:stage:{video_id}:audio", "complete", ex=3600)

        visual_status = redis.get(f"vidsafe:stage:{video_id}:visual")
        if visual_status == "complete":
            _enqueue_fusion(video_id, org_id, data, redis, log)

        log.info(
            "audio_analysis_completed",
            language=language,
            transcript_length=len(transcript),
            toxicity_segments=len(toxicity_segments),
            overall_toxicity=overall_toxicity,
        )


# ── Internal helpers ──────────────────────────────────────────────────


def _empty_results(video_id: str, org_id: str) -> dict:
    """Return empty audio results for videos with no audio."""
    return {
        "video_id": video_id,
        "org_id": org_id,
        "transcript": "",
        "language": "unknown",
        "toxicity_segments": [],
        "overall_toxicity": 0.0,
        "profanity_count": 0,
    }


def _download_from_s3(s3_key: str, local_path: str, settings, log) -> None:
    """Download a file from S3."""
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
    s3.download_file(bucket, s3_key, local_path)
    log.info("audio_downloaded_from_s3", key=s3_key)


def _run_whisper(audio_path: str, settings, log) -> tuple[str, str]:
    """Run OpenAI Whisper transcription. Returns (transcript, language)."""
    try:
        import openai

        client = openai.OpenAI(api_key=settings.openai_api_key)

        with open(audio_path, "rb") as f:
            response = client.audio.transcriptions.create(
                model="whisper-1",
                file=f,
                response_format="verbose_json",
            )

        transcript = response.text if hasattr(response, "text") else str(response)
        language = getattr(response, "language", "en")

        log.info(
            "whisper_transcription_complete",
            length=len(transcript),
            language=language,
        )
        return transcript, language

    except Exception:
        log.exception("whisper_transcription_failed")
        return "", "unknown"


def _run_toxicity(
    transcript: str, settings, log
) -> tuple[list[dict], float, int]:
    """Run toxicity classification using Claude Haiku.

    Returns (toxicity_segments, overall_toxicity, profanity_count).
    """
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

        prompt = f"""Analyze the following transcript for toxicity, hate speech, profanity, and harmful content.

Return a JSON object with:
- "segments": array of {{ "start_ms": int, "end_ms": int, "text": str, "toxicity_score": float 0-1, "categories": [str] }}
- "overall_toxicity": float 0-1
- "profanity_count": int

Transcript:
{transcript[:5000]}

Respond with ONLY valid JSON, no other text."""

        response = client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )

        result_text = response.content[0].text
        parsed = json.loads(result_text)

        segments = parsed.get("segments", [])
        overall = parsed.get("overall_toxicity", 0.0)
        profanity = parsed.get("profanity_count", 0)

        log.info(
            "toxicity_classification_complete",
            segments=len(segments),
            overall=overall,
        )
        return segments, overall, profanity

    except Exception:
        log.exception("toxicity_classification_failed")
        return [], 0.0, 0


def _enqueue_fusion(
    video_id: str, org_id: str, data: dict, redis: Redis, log
) -> None:
    """Enqueue the signal fusion job."""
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
