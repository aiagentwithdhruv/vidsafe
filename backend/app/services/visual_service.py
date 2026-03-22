"""Visual analysis service.

Orchestrates all four CV models (YOLO, NSFW, face detection, OCR) on
extracted video frames and stores per-frame results via the repository.
"""

from __future__ import annotations

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import structlog

from app.core.exceptions import ProcessingError
from app.ml.face_detector import FaceDetector
from app.ml.nsfw_classifier import NSFWClassifier
from app.ml.ocr_extractor import OCRExtractor
from app.ml.yolo_detector import YOLODetector
from app.repositories.visual_result_repo import VisualResultRepo

logger = structlog.get_logger(__name__)

# Thread pool for CPU-bound ML inference
_executor = ThreadPoolExecutor(max_workers=4)


class VisualService:
    """Orchestrates visual analysis across all CV models."""

    def __init__(
        self,
        visual_result_repo: VisualResultRepo | None = None,
        yolo: YOLODetector | None = None,
        nsfw: NSFWClassifier | None = None,
        face: FaceDetector | None = None,
        ocr: OCRExtractor | None = None,
    ) -> None:
        self._repo = visual_result_repo or VisualResultRepo()
        self._yolo = yolo or YOLODetector()
        self._nsfw = nsfw or NSFWClassifier()
        self._face = face or FaceDetector()
        self._ocr = ocr or OCRExtractor()

    async def analyze_frames(
        self,
        video_id: str,
        org_id: str,
        frame_paths: list[str],
        *,
        enable_ocr: bool = True,
        enable_face_detection: bool = True,
        frame_rate_fps: int = 5,
    ) -> dict:
        """Run YOLO + NSFW + face + OCR on all frames and store results.

        Parameters
        ----------
        video_id:
            UUID of the video being analyzed.
        org_id:
            Tenant organization ID.
        frame_paths:
            Ordered list of local file paths to extracted frames.
        enable_ocr:
            Whether to run OCR (can be disabled via analysis_config).
        enable_face_detection:
            Whether to run face detection.
        frame_rate_fps:
            Frame extraction rate (used to compute timestamp_ms).

        Returns
        -------
        dict with summary: max scores per category, total face count,
        all OCR text, frame count analyzed, and processing time.
        """
        log = logger.bind(video_id=video_id, org_id=org_id, frame_count=len(frame_paths))

        if not frame_paths:
            log.warning("visual_analysis_skipped_no_frames")
            return self._empty_summary()

        start = time.monotonic()

        loop = asyncio.get_running_loop()

        # Run all four models concurrently via thread pool (CPU-bound)
        yolo_future = loop.run_in_executor(
            _executor, self._yolo.detect_batch, frame_paths
        )
        nsfw_future = loop.run_in_executor(
            _executor, self._nsfw.classify_batch, frame_paths
        )

        face_future = (
            loop.run_in_executor(_executor, self._face.detect_batch, frame_paths)
            if enable_face_detection
            else asyncio.coroutine(lambda: [{"face_count": 0, "faces": []}] * len(frame_paths))()
        )

        ocr_future = (
            loop.run_in_executor(_executor, self._ocr.extract_batch, frame_paths)
            if enable_ocr
            else asyncio.coroutine(lambda: [{"texts": [], "detections": []}] * len(frame_paths))()
        )

        try:
            yolo_results, nsfw_results, face_results, ocr_results = await asyncio.gather(
                yolo_future, nsfw_future, face_future, ocr_future
            )
        except Exception:
            log.exception("visual_model_inference_failed")
            raise ProcessingError(message="Visual analysis model inference failed.")

        # Build per-frame result rows for storage
        frame_rows: list[dict] = []
        max_scores: dict[str, float] = {}
        total_face_count_max = 0
        all_ocr_texts: list[str] = []

        for idx, frame_path in enumerate(frame_paths):
            timestamp_ms = int((idx / frame_rate_fps) * 1000) if frame_rate_fps > 0 else 0

            detections = yolo_results[idx] if idx < len(yolo_results) else []
            nsfw = nsfw_results[idx] if idx < len(nsfw_results) else {}
            faces = face_results[idx] if idx < len(face_results) else {}
            ocr_data = ocr_results[idx] if idx < len(ocr_results) else {}

            nsfw_score = nsfw.get("nsfw_score", 0.0)
            face_count = faces.get("face_count", 0)
            ocr_texts = ocr_data.get("texts", [])

            # Track max scores across all frames
            if nsfw_score > max_scores.get("nudity", 0.0):
                max_scores["nudity"] = nsfw_score

            for det in detections:
                cat = det.get("category", "other")
                conf = det.get("confidence", 0.0)
                if conf > max_scores.get(cat, 0.0):
                    max_scores[cat] = conf

            total_face_count_max = max(total_face_count_max, face_count)
            all_ocr_texts.extend(ocr_texts)

            frame_rows.append({
                "video_id": video_id,
                "frame_index": idx,
                "timestamp_ms": timestamp_ms,
                "frame_s3_key": None,  # Populated by worker after S3 upload
                "detections": detections,
                "nsfw_score": nsfw_score,
                "face_count": face_count,
                "ocr_text": ocr_texts if ocr_texts else None,
                "scene_category": nsfw.get("categories", [None])[0] if nsfw.get("categories") else None,
                "model_versions": {
                    "yolo": self._yolo.model_name,
                    "nsfw": "clip-vit-base-patch32",
                    "face": "mediapipe_v1",
                    "ocr": "paddleocr_en",
                },
            })

        # Persist all frame results in bulk
        try:
            await self._repo.bulk_create(org_id, frame_rows)
        except Exception:
            log.exception("visual_results_storage_failed")
            raise ProcessingError(message="Failed to store visual analysis results.")

        elapsed = time.monotonic() - start

        summary = {
            "frames_analyzed": len(frame_paths),
            "max_scores": max_scores,
            "face_count_max": total_face_count_max,
            "ocr_text_count": len(all_ocr_texts),
            "ocr_texts": list(set(all_ocr_texts)),
            "processing_time_seconds": round(elapsed, 3),
        }

        log.info(
            "visual_analysis_complete",
            frames_analyzed=summary["frames_analyzed"],
            max_scores=summary["max_scores"],
            face_count_max=summary["face_count_max"],
            processing_time_s=summary["processing_time_seconds"],
        )

        return summary

    @staticmethod
    def _empty_summary() -> dict:
        """Return an empty visual analysis summary."""
        return {
            "frames_analyzed": 0,
            "max_scores": {},
            "face_count_max": 0,
            "ocr_text_count": 0,
            "ocr_texts": [],
            "processing_time_seconds": 0.0,
        }
