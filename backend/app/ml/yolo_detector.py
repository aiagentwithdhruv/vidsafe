"""YOLO v8 object detection wrapper."""

from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)

# Lazy import to avoid loading in API process
_model = None

# Categories we care about for content moderation
MODERATION_LABELS = {
    "knife": "weapons",
    "scissors": "weapons",
    "gun": "weapons",
    "rifle": "weapons",
    "pistol": "weapons",
    "sword": "weapons",
    "person": "people",
    "car": "vehicle",
    "truck": "vehicle",
    "blood": "violence",
    "fire": "danger",
    "smoke": "danger",
}


def _get_model(model_name: str = "yolov8n.pt"):
    """Load YOLO model (cached singleton)."""
    global _model
    if _model is None:
        from ultralytics import YOLO
        _model = YOLO(model_name)
        logger.info("yolo_model_loaded", model=model_name)
    return _model


class YOLODetector:
    """YOLO v8 object detection for content moderation."""

    def __init__(self, model_name: str = "yolov8n.pt", confidence_threshold: float = 0.25):
        self.model_name = model_name
        self.confidence_threshold = confidence_threshold

    def detect(self, frame_path: str) -> list[dict]:
        """Run object detection on a single frame.

        Args:
            frame_path: Path to image file.

        Returns:
            List of detections: [{label, confidence, bbox, category}]
        """
        model = _get_model(self.model_name)

        try:
            results = model(frame_path, conf=self.confidence_threshold, verbose=False)
        except Exception as e:
            logger.error("yolo_detection_failed", frame=frame_path, error=str(e))
            return []

        detections = []
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue

            for i in range(len(boxes)):
                cls_id = int(boxes.cls[i].item())
                label = model.names.get(cls_id, f"class_{cls_id}")
                conf = round(float(boxes.conf[i].item()), 4)
                bbox = boxes.xyxy[i].tolist()
                bbox = [round(v, 1) for v in bbox]

                category = MODERATION_LABELS.get(label, "other")

                detections.append({
                    "label": label,
                    "confidence": conf,
                    "bbox": bbox,
                    "category": category,
                })

        logger.debug(
            "yolo_detection_complete",
            frame=Path(frame_path).name,
            detection_count=len(detections),
        )
        return detections

    def detect_batch(self, frame_paths: list[str]) -> list[list[dict]]:
        """Run detection on multiple frames.

        Returns:
            List of detection lists, one per frame.
        """
        model = _get_model(self.model_name)
        all_detections = []

        try:
            results = model(frame_paths, conf=self.confidence_threshold, verbose=False)
        except Exception as e:
            logger.error("yolo_batch_detection_failed", error=str(e))
            return [[] for _ in frame_paths]

        for result in results:
            detections = []
            boxes = result.boxes
            if boxes is not None:
                for i in range(len(boxes)):
                    cls_id = int(boxes.cls[i].item())
                    label = model.names.get(cls_id, f"class_{cls_id}")
                    conf = round(float(boxes.conf[i].item()), 4)
                    bbox = boxes.xyxy[i].tolist()
                    bbox = [round(v, 1) for v in bbox]
                    category = MODERATION_LABELS.get(label, "other")
                    detections.append({
                        "label": label,
                        "confidence": conf,
                        "bbox": bbox,
                        "category": category,
                    })
            all_detections.append(detections)

        logger.info(
            "yolo_batch_complete",
            frame_count=len(frame_paths),
            total_detections=sum(len(d) for d in all_detections),
        )
        return all_detections
