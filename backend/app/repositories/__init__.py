"""VidSafe repository layer.

Each repository wraps a single Supabase table (or small group of related
tables) and exposes typed async methods.  All tenant-scoped queries filter
by ``organization_id``.
"""

from app.repositories.analytics_repo import AnalyticsRepo
from app.repositories.api_key_repo import ApiKeyRepo
from app.repositories.audit_repo import AuditRepo
from app.repositories.audio_result_repo import AudioResultRepo
from app.repositories.decision_repo import DecisionRepo
from app.repositories.fusion_repo import FusionRepo
from app.repositories.job_repo import JobRepo
from app.repositories.organization_repo import OrganizationRepo
from app.repositories.policy_repo import PolicyRepo
from app.repositories.review_repo import ReviewRepo
from app.repositories.user_repo import UserRepo
from app.repositories.video_repo import VideoRepo
from app.repositories.visual_result_repo import VisualResultRepo
from app.repositories.webhook_repo import WebhookRepo

__all__ = [
    "AnalyticsRepo",
    "ApiKeyRepo",
    "AuditRepo",
    "AudioResultRepo",
    "DecisionRepo",
    "FusionRepo",
    "JobRepo",
    "OrganizationRepo",
    "PolicyRepo",
    "ReviewRepo",
    "UserRepo",
    "VideoRepo",
    "VisualResultRepo",
    "WebhookRepo",
]
