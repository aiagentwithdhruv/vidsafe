"""PaddleOCR text extraction from video frames."""

import structlog

logger = structlog.get_logger(__name__)

_ocr = None


def _get_ocr():
    """Load PaddleOCR (cached singleton)."""
    global _ocr
    if _ocr is None:
        try:
            from paddleocr import PaddleOCR
            _ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            logger.info("ocr_loaded", model="paddleocr_en")
        except ImportError:
            logger.warning("paddleocr_not_installed")
            _ocr = "fallback"
    return _ocr


class OCRExtractor:
    """Extract text from video frames using PaddleOCR."""

    def __init__(self, confidence_threshold: float = 0.6):
        self.confidence_threshold = confidence_threshold

    def extract(self, frame_path: str) -> dict:
        """Extract text from a single frame.

        Args:
            frame_path: Path to image file.

        Returns:
            Dict with texts (list[str]), detections (list of {text, confidence, bbox}).
        """
        ocr = _get_ocr()

        if ocr == "fallback":
            return {"texts": [], "detections": []}

        try:
            result = ocr.ocr(frame_path, cls=True)

            detections = []
            texts = []

            if result and result[0]:
                for line in result[0]:
                    bbox_points = line[0]
                    text = line[1][0]
                    confidence = round(float(line[1][1]), 4)

                    if confidence < self.confidence_threshold:
                        continue

                    x_coords = [p[0] for p in bbox_points]
                    y_coords = [p[1] for p in bbox_points]
                    bbox = [
                        round(min(x_coords), 1),
                        round(min(y_coords), 1),
                        round(max(x_coords), 1),
                        round(max(y_coords), 1),
                    ]

                    detections.append({
                        "text": text,
                        "confidence": confidence,
                        "bbox": bbox,
                    })
                    texts.append(text)

            return {
                "texts": texts,
                "detections": detections,
            }

        except Exception as e:
            logger.error("ocr_extraction_failed", frame=frame_path, error=str(e))
            return {"texts": [], "detections": []}

    def extract_batch(self, frame_paths: list[str]) -> list[dict]:
        """Extract text from multiple frames."""
        return [self.extract(path) for path in frame_paths]
