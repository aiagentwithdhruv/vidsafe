"""MediaPipe face detection wrapper."""

import structlog

logger = structlog.get_logger(__name__)

_detector = None


def _get_detector():
    """Load MediaPipe face detector (cached singleton)."""
    global _detector
    if _detector is None:
        try:
            import mediapipe as mp
            _detector = mp.solutions.face_detection.FaceDetection(
                model_selection=1,
                min_detection_confidence=0.5,
            )
            logger.info("face_detector_loaded", model="mediapipe_face_detection")
        except ImportError:
            logger.warning("mediapipe_not_installed")
            _detector = "fallback"
    return _detector


class FaceDetector:
    """Face detection using MediaPipe."""

    def __init__(self, min_confidence: float = 0.5):
        self.min_confidence = min_confidence

    def detect(self, frame_path: str) -> dict:
        """Detect faces in a single frame.

        Args:
            frame_path: Path to image file.

        Returns:
            Dict with face_count, faces (list of {bbox, confidence}).
        """
        detector = _get_detector()

        if detector == "fallback":
            return {"face_count": 0, "faces": []}

        try:
            import cv2
            image = cv2.imread(frame_path)
            if image is None:
                return {"face_count": 0, "faces": []}

            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            h, w, _ = image.shape

            results = detector.process(rgb)

            faces = []
            if results.detections:
                for detection in results.detections:
                    confidence = round(detection.score[0], 4)
                    if confidence < self.min_confidence:
                        continue

                    bbox = detection.location_data.relative_bounding_box
                    faces.append({
                        "bbox": [
                            round(bbox.xmin * w, 1),
                            round(bbox.ymin * h, 1),
                            round((bbox.xmin + bbox.width) * w, 1),
                            round((bbox.ymin + bbox.height) * h, 1),
                        ],
                        "confidence": confidence,
                    })

            return {
                "face_count": len(faces),
                "faces": faces,
            }

        except Exception as e:
            logger.error("face_detection_failed", frame=frame_path, error=str(e))
            return {"face_count": 0, "faces": []}

    def detect_batch(self, frame_paths: list[str]) -> list[dict]:
        """Detect faces in multiple frames."""
        return [self.detect(path) for path in frame_paths]
