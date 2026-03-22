"""FFmpeg-based video frame extraction."""

import subprocess
import tempfile
import os
from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)


class FrameExtractor:
    """Extract frames from video files using FFmpeg."""

    def __init__(self, fps: int = 5):
        self.fps = fps

    def extract_frames(
        self, video_path: str, output_dir: str | None = None, max_frames: int = 3000
    ) -> list[str]:
        """Extract frames from video at configured FPS.

        Args:
            video_path: Path to video file.
            output_dir: Directory to save frames. Created if None.
            max_frames: Maximum frames to extract.

        Returns:
            List of frame file paths (PNG).
        """
        if output_dir is None:
            output_dir = tempfile.mkdtemp(prefix="vidsafe_frames_")
        else:
            os.makedirs(output_dir, exist_ok=True)

        output_pattern = os.path.join(output_dir, "frame_%06d.png")

        cmd = [
            "ffmpeg",
            "-i", video_path,
            "-vf", f"fps={self.fps}",
            "-frames:v", str(max_frames),
            "-q:v", "2",
            output_pattern,
            "-y",
            "-loglevel", "error",
        ]

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300
            )
            if result.returncode != 0:
                logger.error(
                    "ffmpeg_frame_extraction_failed",
                    video_path=video_path,
                    stderr=result.stderr[:500],
                )
                raise RuntimeError(f"FFmpeg failed: {result.stderr[:200]}")
        except subprocess.TimeoutExpired:
            logger.error("ffmpeg_timeout", video_path=video_path)
            raise RuntimeError("FFmpeg frame extraction timed out")

        frames = sorted(Path(output_dir).glob("frame_*.png"))
        frame_paths = [str(f) for f in frames]

        logger.info(
            "frames_extracted",
            video_path=video_path,
            frame_count=len(frame_paths),
            fps=self.fps,
        )
        return frame_paths

    def extract_audio(self, video_path: str, output_path: str | None = None) -> str:
        """Extract audio track from video as WAV.

        Args:
            video_path: Path to video file.
            output_path: Output WAV path. Auto-generated if None.

        Returns:
            Path to extracted audio file.
        """
        if output_path is None:
            output_path = tempfile.mktemp(suffix=".wav", prefix="vidsafe_audio_")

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

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300
            )
            if result.returncode != 0:
                logger.error(
                    "ffmpeg_audio_extraction_failed",
                    video_path=video_path,
                    stderr=result.stderr[:500],
                )
                raise RuntimeError(f"FFmpeg audio extraction failed: {result.stderr[:200]}")
        except subprocess.TimeoutExpired:
            logger.error("ffmpeg_audio_timeout", video_path=video_path)
            raise RuntimeError("FFmpeg audio extraction timed out")

        logger.info("audio_extracted", video_path=video_path, output=output_path)
        return output_path

    def get_video_info(self, video_path: str) -> dict:
        """Get video metadata (duration, resolution, codec).

        Returns:
            Dict with duration_seconds, width, height, codec, fps.
        """
        cmd = [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            video_path,
        ]

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=30
            )
            if result.returncode != 0:
                raise RuntimeError(f"ffprobe failed: {result.stderr[:200]}")

            import json
            data = json.loads(result.stdout)

            video_stream = next(
                (s for s in data.get("streams", []) if s["codec_type"] == "video"),
                None,
            )
            fmt = data.get("format", {})

            info = {
                "duration_seconds": float(fmt.get("duration", 0)),
                "file_size_bytes": int(fmt.get("size", 0)),
                "format_name": fmt.get("format_name", ""),
            }

            if video_stream:
                info["width"] = int(video_stream.get("width", 0))
                info["height"] = int(video_stream.get("height", 0))
                info["codec"] = video_stream.get("codec_name", "")
                r_frame_rate = video_stream.get("r_frame_rate", "30/1")
                num, den = r_frame_rate.split("/")
                info["fps"] = round(int(num) / max(int(den), 1), 2)

            return info

        except Exception as e:
            logger.error("ffprobe_failed", video_path=video_path, error=str(e))
            return {"duration_seconds": 0, "file_size_bytes": 0}
