"""Integration modules for external services.

Each module wraps a single external dependency (Supabase, Redis, S3,
OpenAI, Anthropic, Slack) and exposes a clean async-first interface
consumed by the services layer.
"""

from app.integrations.anthropic_client import classify_toxicity
from app.integrations.openai_client import transcribe_audio
from app.integrations.redis_client import (
    cache_delete,
    cache_get,
    cache_set,
    check_rate_limit,
    enqueue_job,
    get_job_status,
    get_queue_depth,
    get_redis,
)
from app.integrations.s3_client import (
    delete_file,
    download_file,
    file_exists,
    generate_presigned_url,
    get_s3,
    upload_bytes,
    upload_file,
)
from app.integrations.slack_client import send_alert, send_moderation_alert
from app.integrations.supabase_client import get_supabase, set_tenant_context

__all__ = [
    # Supabase
    "get_supabase",
    "set_tenant_context",
    # Redis
    "get_redis",
    "enqueue_job",
    "get_job_status",
    "get_queue_depth",
    "cache_get",
    "cache_set",
    "cache_delete",
    "check_rate_limit",
    # S3
    "get_s3",
    "upload_file",
    "upload_bytes",
    "download_file",
    "generate_presigned_url",
    "delete_file",
    "file_exists",
    # OpenAI
    "transcribe_audio",
    # Anthropic
    "classify_toxicity",
    # Slack
    "send_alert",
    "send_moderation_alert",
]
