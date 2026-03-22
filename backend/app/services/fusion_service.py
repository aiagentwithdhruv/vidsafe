"""Signal fusion service.

Combines visual and audio analysis results into unified per-category
scores using a deterministic max-signal algorithm.
"""

from __future__ import annotations

import time

import structlog

from app.core.exceptions import NotFoundError, ProcessingError
from app.repositories.audio_result_repo import AudioResultRepo
from app.repositories.fusion_repo import FusionRepo
from app.repositories.visual_result_repo import VisualResultRepo

logger = structlog.get_logger(__name__)

# Categories tracked across both visual and audio signals
_ALL_CATEGORIES = frozenset({
    "nudity", "violence", "weapons", "hate_speech",
    "harassment", "sexual_content", "self_harm",
    "profanity", "spam", "misinformation",
})


class FusionService:
    """Combines visual + audio signals into a unified assessment."""

    def __init__(
        self,
        visual_result_repo: VisualResultRepo | None = None,
        audio_result_repo: AudioResultRepo | None = None,
        fusion_repo: FusionRepo | None = None,
    ) -> None:
        self._visual_repo = visual_result_repo or VisualResultRepo()
        self._audio_repo = audio_result_repo or AudioResultRepo()
        self._fusion_repo = fusion_repo or FusionRepo()

    async def fuse_signals(
        self,
        video_id: str,
        org_id: str,
    ) -> dict:
        """Combine visual and audio results into unified scores.

        Algorithm: take the max score per category across visual and audio
        signals. Combined confidence is the max of all combined scores.

        Parameters
        ----------
        video_id:
            UUID of the video to fuse signals for.
        org_id:
            Tenant organization ID.

        Returns
        -------
        dict with combined_scores, flagged_categories, combined_confidence,
        visual_max_scores, and audio_scores.

        Raises
        ------
        NotFoundError
            If neither visual nor audio results exist.
        """
        log = logger.bind(video_id=video_id, org_id=org_id)
        start = time.monotonic()

        # -- Fetch visual results --
        visual_rows = await self._visual_repo.get_by_video_id(org_id, video_id)
        visual_max_scores = self._compute_visual_max_scores(visual_rows)

        # -- Fetch audio results --
        audio_result = await self._audio_repo.get_by_video_id(org_id, video_id)
        audio_scores = self._extract_audio_scores(audio_result)

        if not visual_rows and not audio_result:
            raise NotFoundError(
                message="No analysis results found for video.",
                details={"video_id": video_id},
            )

        # -- Max-signal fusion --
        combined_scores: dict[str, float] = {}
        for category in _ALL_CATEGORIES:
            visual_score = visual_max_scores.get(category, 0.0)
            audio_score = audio_scores.get(category, 0.0)
            combined = max(visual_score, audio_score)
            if combined > 0.0:
                combined_scores[category] = round(combined, 4)

        # Flag categories above a low threshold (0.3) for policy engine evaluation
        flagged_categories = [
            cat for cat, score in combined_scores.items() if score >= 0.3
        ]

        # Combined confidence is the maximum across all signals
        combined_confidence = max(combined_scores.values()) if combined_scores else 0.0
        combined_confidence = round(combined_confidence, 4)

        elapsed = time.monotonic() - start

        # -- Persist fusion result --
        fusion_data = {
            "video_id": video_id,
            "visual_max_scores": visual_max_scores,
            "audio_scores": audio_scores,
            "combined_scores": combined_scores,
            "combined_confidence": combined_confidence,
            "flagged_categories": flagged_categories,
            "fusion_algorithm": "max_signal",
        }

        try:
            await self._fusion_repo.create(org_id, fusion_data)
        except Exception:
            log.exception("fusion_result_storage_failed")
            raise ProcessingError(message="Failed to store fusion results.")

        log.info(
            "signal_fusion_complete",
            combined_confidence=combined_confidence,
            flagged_categories=flagged_categories,
            processing_time_s=round(elapsed, 3),
        )

        return {
            "combined_scores": combined_scores,
            "flagged_categories": flagged_categories,
            "combined_confidence": combined_confidence,
            "visual_max_scores": visual_max_scores,
            "audio_scores": audio_scores,
        }

    @staticmethod
    def _compute_visual_max_scores(frame_rows: list[dict]) -> dict[str, float]:
        """Compute max score per category across all analyzed frames.

        Combines YOLO detection categories with NSFW scores. NSFW score
        maps to the 'nudity' category. YOLO detections map to their
        respective categories (weapons, violence, etc.).
        """
        max_scores: dict[str, float] = {}

        for row in frame_rows:
            # NSFW score -> nudity category
            nsfw_score = row.get("nsfw_score", 0.0)
            if nsfw_score > max_scores.get("nudity", 0.0):
                max_scores["nudity"] = nsfw_score

            # YOLO detections -> per-category max
            detections = row.get("detections", [])
            if isinstance(detections, list):
                for det in detections:
                    cat = det.get("category", "other")
                    conf = det.get("confidence", 0.0)
                    if cat != "other" and conf > max_scores.get(cat, 0.0):
                        max_scores[cat] = conf

        return {k: round(v, 4) for k, v in max_scores.items()}

    @staticmethod
    def _extract_audio_scores(audio_result: dict | None) -> dict[str, float]:
        """Extract per-category scores from audio analysis results.

        Maps Haiku toxicity categories to our unified category set.
        Also adds overall_toxicity as a general 'toxicity' score and
        profanity count as a normalized profanity score.
        """
        if not audio_result:
            return {}

        scores: dict[str, float] = {}

        # Map toxicity segments categories
        segments = audio_result.get("toxicity_segments", [])
        if isinstance(segments, list):
            for seg in segments:
                seg_cats = seg.get("categories", [])
                seg_score = seg.get("score", 0.0)
                for cat in seg_cats:
                    if seg_score > scores.get(cat, 0.0):
                        scores[cat] = seg_score

        # Overall toxicity as a general signal
        overall = audio_result.get("overall_toxicity", 0.0)
        if overall > 0.0:
            # Map overall toxicity to hate_speech if not already present
            if overall > scores.get("hate_speech", 0.0):
                scores["hate_speech"] = overall

        # Profanity count -> normalized score (cap at 1.0, 10+ = 1.0)
        profanity_count = audio_result.get("profanity_count", 0)
        if profanity_count > 0:
            profanity_score = min(profanity_count / 10.0, 1.0)
            if profanity_score > scores.get("profanity", 0.0):
                scores["profanity"] = round(profanity_score, 4)

        return {k: round(v, 4) for k, v in scores.items()}
