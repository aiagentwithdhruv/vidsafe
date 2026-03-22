"""OpenAI Whisper integration for VidSafe.

Wraps the Whisper speech-to-text API used for audio transcription
during the video moderation pipeline.
"""

from __future__ import annotations

import time
from pathlib import Path

import structlog
from openai import AsyncOpenAI

from app.core.config import get_settings

logger = structlog.get_logger(__name__)

_client: AsyncOpenAI | None = None

# Whisper pricing: $0.006 per minute of audio
_WHISPER_COST_PER_MINUTE = 0.006


def _get_client() -> AsyncOpenAI:
    """Return a cached async OpenAI client."""
    global _client  # noqa: PLW0603
    if _client is None:
        settings = get_settings()
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY must be set")
        _client = AsyncOpenAI(api_key=settings.openai_api_key)
        logger.info("openai_client_initialized")
    return _client


async def transcribe_audio(
    audio_path: str,
    language: str | None = None,
) -> dict:
    """Transcribe an audio file using the Whisper API.

    Parameters
    ----------
    audio_path:
        Local filesystem path to the audio file (mp3, wav, m4a, etc.).
    language:
        Optional ISO-639-1 language hint (e.g. ``"en"``).

    Returns
    -------
    dict with keys:
        - transcript (str): The transcribed text.
        - language (str): Detected or supplied language code.
        - duration_seconds (float): Audio duration in seconds.
        - cost_usd (float): Estimated API cost.
    """
    client = _get_client()
    path = Path(audio_path)

    if not path.exists():
        logger.error("audio_file_not_found", path=audio_path)
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    start = time.monotonic()

    try:
        with open(path, "rb") as audio_file:
            kwargs: dict = {
                "model": "whisper-1",
                "file": audio_file,
                "response_format": "verbose_json",
            }
            if language:
                kwargs["language"] = language

            response = await client.audio.transcriptions.create(**kwargs)

        elapsed = time.monotonic() - start
        duration_seconds: float = getattr(response, "duration", 0.0) or 0.0
        detected_language: str = getattr(response, "language", language or "unknown")
        transcript: str = response.text or ""
        cost_usd = duration_seconds * _WHISPER_COST_PER_MINUTE / 60.0

        logger.info(
            "whisper_transcription_complete",
            path=audio_path,
            duration_s=round(duration_seconds, 2),
            language=detected_language,
            cost_usd=round(cost_usd, 6),
            latency_s=round(elapsed, 2),
            transcript_length=len(transcript),
        )

        return {
            "transcript": transcript,
            "language": detected_language,
            "duration_seconds": duration_seconds,
            "cost_usd": cost_usd,
        }

    except FileNotFoundError:
        raise
    except Exception:
        logger.exception("whisper_transcription_failed", path=audio_path)
        raise
