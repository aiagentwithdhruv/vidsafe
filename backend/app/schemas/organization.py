"""Organization and member schemas."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, EmailStr, Field


class UserRole(str, Enum):
    admin = "admin"
    moderator = "moderator"
    lead = "lead"
    viewer = "viewer"


class Plan(str, Enum):
    starter = "starter"
    pro = "pro"
    enterprise = "enterprise"


class OrganizationResponse(BaseModel):
    id: str
    name: str
    slug: str
    plan: str
    monthly_minutes_quota: int
    monthly_minutes_used: int
    settings: dict | None = None
    created_at: datetime


class OrganizationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    settings: dict | None = None


class MemberResponse(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    last_login_at: datetime | None = None
    created_at: datetime


class MemberListResponse(BaseModel):
    data: list[MemberResponse]


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: UserRole = UserRole.moderator
    display_name: str | None = None


class UpdateMemberRequest(BaseModel):
    role: UserRole


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    rate_limit_per_minute: int = Field(default=100, ge=1, le=10000)
    allowed_origins: list[str] | None = None
    expires_at: datetime | None = None


class ApiKeyResponse(BaseModel):
    id: str
    name: str
    key_prefix: str
    rate_limit_per_minute: int
    status: str
    total_requests: int
    last_used_at: datetime | None = None
    expires_at: datetime | None = None
    created_at: datetime


class ApiKeyCreatedResponse(ApiKeyResponse):
    key: str  # Full key, shown only once
