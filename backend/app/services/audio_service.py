"""Audio analysis service.

Transcribes audio with OpenAI Whisper and classifies toxicity with
Claude Haiku. Stores results via the audio result repository.
"""

from __future__ import annotations

import time

import structlog

from app.core.exceptions import ProcessingError
from app.integrations.anthropic_client import classify_toxicity
from app.integrations.openai_client import transcribe_audio
from app.repositories.audio_result_repo import AudioResultRepo

logger = structlog.get_logger(__name__)

# Profanity word list (basic set -- extend in production)
_PROFANITY_WORDS = frozenset({
    "fuck", "shit", "damn", "ass", "bitch", "bastard", "crap",
    "dick", "piss", "hell", "slut", "whore", "cunt",
})


class AudioService:
    """Orchestrates audio transcription and toxicity classification."""

    def __init__(
        self,
        audio_result_repo: AudioResultRepo | None = None,
    ) -> None:
        self._repo = audio_result_repo or AudioResultRepo()

    async def analyze_audio(
        self,
        video_id: str,
        org_id: str,
        audio_path: str,
    ) -> dict:
        """Transcribe audio and classify toxicity.

        Parameters
        ----------
        video_id:
            UUID of the video being analyzed.
        org_id:
            Tenant organization ID.
        audio_path:
            Local filesystem path to the extracted audio file.

        Returns
        -------
        dict with transcript, language, overall_toxicity, profanity_count,
        toxicity_segments, and cost breakdown.
        """
        log = logger.bind(video_id=video_id, org_id=org_id)
        start = time.monotonic()

        # -- Step 1: Whisper transcription --
        try:
            whisper_result = await transcribe_audio(audio_path)
        except FileNotFoundError:
            log.error("audio_file_not_found", path=audio_path)
            raise ProcessingError(
                message="Audio file not found for transcription.",
                details={"audio_path": audio_path},
            )
        except Exception:
            log.exception("whisper_transcription_failed")
            raise ProcessingError(message="Audio transcription failed.")

        transcript: str = whisper_result.get("transcript", "")
        language: str = whisper_result.get("language", "unknown")
        whisper_cost: float = whisper_result.get("cost_usd", 0.0)
        duration_seconds: float = whisper_result.get("duration_seconds", 0.0)

        log.info(
            "whisper_complete",
            language=language,
            transcript_len=len(transcript),
            cost_usd=round(whisper_cost, 6),
        )

        # -- Step 2: Haiku toxicity classification --
        try:
            toxicity_result = await classify_toxicity(transcript)
        except Exception:
            log.exception("toxicity_classification_failed")
            raise ProcessingError(message="Toxicity classification failed.")

        overall_toxicity: float = toxicity_result.get("overall_toxicity", 0.0)
        categories: dict[str, float] = toxicity_result.get("categories", {})
        flagged_segments: list[dict] = toxicity_result.get("flagged_segments", [])
        toxicity_cost: float = toxicity_result.get("cost_usd", 0.0)

        # -- Step 3: Profanity counting --
        profanity_count = self._count_profanity(transcript)

        # -- Step 4: Build toxicity segments for storage --
        toxicity_segments = []
        for seg in flagged_segments:
            toxicity_segments.append({
                "start_ms": 0,  # Haiku returns text excerpts, not timestamps
                "end_ms": 0,
                "text": seg.get("text", ""),
                "score": seg.get("severity", 0.0),
                "categories": [seg.get("category", "unknown")],
            })

        elapsed = time.monotonic() - start

        # -- Step 5: Store results --
        record = {
            "video_id": video_id,
            "transcript": transcript,
            "language": language,
            "overall_toxicity": overall_toxicity,
            "profanity_count": profanity_count,
            "toxicity_segments": toxicity_segments,
            "whisper_model": "whisper-1",
            "whisper_cost_usd": whisper_cost,
            "toxicity_model": "claude-3-haiku-20240307",
            "toxicity_cost_usd": toxicity_cost,
            "processing_time_ms": int(elapsed * 1000),
        }

        try:
            await self._repo.create(org_id, record)
        except Exception:
            log.exception("audio_result_storage_failed")
            raise ProcessingError(message="Failed to store audio analysis results.")

        summary = {
            "transcript": transcript,
            "language": language,
            "overall_toxicity": overall_toxicity,
            "profanity_count": profanity_count,
            "toxicity_categories": categories,
            "toxicity_segments": toxicity_segments,
            "duration_seconds": duration_seconds,
            "cost_usd": {
                "whisper": round(whisper_cost, 6),
                "toxicity": round(toxicity_cost, 6),
                "total": round(whisper_cost + toxicity_cost, 6),
            },
            "processing_time_seconds": round(elapsed, 3),
        }

        log.info(
            "audio_analysis_complete",
            overall_toxicity=overall_toxicity,
            profanity_count=profanity_count,
            cost_total=summary["cost_usd"]["total"],
            processing_time_s=summary["processing_time_seconds"],
        )

        return summary

    @staticmethod
    def _count_profanity(text: str) -> int:
        """Count occurrences of known profanity words in *text*."""
        if not text:
            return 0
        words = text.lower().split()
        return sum(1 for w in words if w.strip(".,!?;:'\"") in _PROFANITY_WORDS)
