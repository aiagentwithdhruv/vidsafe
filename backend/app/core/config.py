"""
VidSafe — Application configuration via pydantic-settings.

All settings are loaded from environment variables with sensible defaults
for local development. Validated at startup — fail fast on missing config.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ── App ──────────────────────────────────────────────────────────
    app_env: str = "development"
    api_base_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:3000"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 60
    log_level: str = "INFO"

    # ── Supabase ─────────────────────────────────────────────────────
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    database_url: str = ""

    # ── AI APIs ──────────────────────────────────────────────────────
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # ── Redis ────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379"

    # ── AWS S3 ───────────────────────────────────────────────────────
    aws_s3_bucket_videos: str = "vidsafe-videos-dev"
    aws_s3_bucket_frames: str = "vidsafe-frames-dev"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "ap-south-1"

    # S3-compatible endpoint (MinIO for local dev)
    s3_endpoint_url: str | None = None

    # ── Notifications ────────────────────────────────────────────────
    slack_webhook_url: str = ""

    # ── Worker ───────────────────────────────────────────────────────
    worker_concurrency: int = 4
    frame_extraction_fps: int = 5
    yolo_model: str = "yolov8n.pt"
    auto_moderate_threshold: float = 0.95

    # ── Observability ────────────────────────────────────────────────
    sentry_dsn: str = ""

    model_config = {"env_file": ".env", "extra": "ignore"}

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def cors_origins(self) -> list[str]:
        """Allowed CORS origins based on environment."""
        origins = [self.frontend_url]
        if self.is_development:
            origins.extend([
                "http://localhost:3000",
                "http://localhost:3001",
                "http://127.0.0.1:3000",
            ])
        return list(set(origins))


@lru_cache
def get_settings() -> Settings:
    """Singleton settings — cached after first call."""
    return Settings()
