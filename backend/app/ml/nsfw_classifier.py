"""NSFW content classifier for frame-level safety scoring."""

import structlog
import numpy as np

logger = structlog.get_logger(__name__)

_classifier = None


def _get_classifier():
    """Load NSFW classifier (cached singleton).

    Uses a simple approach with CLIP for zero-shot classification.
    Can be swapped for a dedicated NSFW model in production.
    """
    global _classifier
    if _classifier is None:
        try:
            from transformers import pipeline
            _classifier = pipeline(
                "zero-shot-classification",
                model="openai/clip-vit-base-patch32",
                device=-1,
            )
            logger.info("nsfw_classifier_loaded", model="clip-vit-base-patch32")
        except ImportError:
            logger.warning("nsfw_classifier_fallback", reason="transformers not installed")
            _classifier = "fallback"
    return _classifier


class NSFWClassifier:
    """Binary NSFW classifier with severity scoring (0.0-1.0)."""

    CANDIDATE_LABELS = ["safe content", "nudity", "sexual content", "violence", "gore"]

    def __init__(self, threshold: float = 0.5):
        self.threshold = threshold

    def classify(self, frame_path: str) -> dict:
        """Classify a single frame for NSFW content.

        Args:
            frame_path: Path to image file.

        Returns:
            Dict with nsfw_score (0.0-1.0), is_nsfw (bool), categories.
        """
        classifier = _get_classifier()

        if classifier == "fallback":
            return self._fallback_classify(frame_path)

        try:
            from PIL import Image
            image = Image.open(frame_path).convert("RGB")

            result = classifier(image, candidate_labels=self.CANDIDATE_LABELS)

            label_scores = dict(zip(result["labels"], result["scores"]))
            nsfw_score = max(
                label_scores.get("nudity", 0),
                label_scores.get("sexual content", 0),
                label_scores.get("violence", 0) * 0.8,
                label_scores.get("gore", 0) * 0.9,
            )
            nsfw_score = round(nsfw_score, 4)

            flagged_categories = [
                label for label, score in label_scores.items()
                if label != "safe content" and score > self.threshold
            ]

            return {
                "nsfw_score": nsfw_score,
                "is_nsfw": nsfw_score > self.threshold,
                "categories": flagged_categories,
                "label_scores": {k: round(v, 4) for k, v in label_scores.items()},
            }

        except Exception as e:
            logger.error("nsfw_classification_failed", frame=frame_path, error=str(e))
            return {"nsfw_score": 0.0, "is_nsfw": False, "categories": [], "label_scores": {}}

    def _fallback_classify(self, frame_path: str) -> dict:
        """Fallback classification using basic image statistics.

        This is a placeholder. In production, use a proper NSFW model.
        """
        try:
            from PIL import Image
            image = Image.open(frame_path).convert("RGB")
            arr = np.array(image)

            skin_mask = (
                (arr[:, :, 0] > 95) & (arr[:, :, 1] > 40) & (arr[:, :, 2] > 20)
                & (arr[:, :, 0] > arr[:, :, 1]) & (arr[:, :, 0] > arr[:, :, 2])
                & (np.abs(arr[:, :, 0].astype(int) - arr[:, :, 1].astype(int)) > 15)
            )
            skin_ratio = skin_mask.sum() / skin_mask.size
            nsfw_score = round(min(skin_ratio * 2.0, 1.0), 4)

            return {
                "nsfw_score": nsfw_score,
                "is_nsfw": nsfw_score > self.threshold,
                "categories": ["skin_tone_heuristic"] if nsfw_score > self.threshold else [],
                "label_scores": {"skin_ratio": round(skin_ratio, 4)},
            }
        except Exception as e:
            logger.error("nsfw_fallback_failed", error=str(e))
            return {"nsfw_score": 0.0, "is_nsfw": False, "categories": [], "label_scores": {}}

    def classify_batch(self, frame_paths: list[str]) -> list[dict]:
        """Classify multiple frames."""
        return [self.classify(path) for path in frame_paths]
