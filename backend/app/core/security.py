"""
VidSafe — Authentication, authorization, and API key management.

Provides:
- JWT decoding and validation (Supabase-issued tokens)
- API key hashing and verification
- FastAPI dependencies: get_current_user, get_current_org, require_role
- Role enum for RBAC
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from enum import StrEnum
from typing import Annotated, Any

import jwt
from fastapi import Depends, Header, Request
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError


# ── Role Enum ────────────────────────────────────────────────────────


class Role(StrEnum):
    ADMIN = "admin"
    MODERATOR = "moderator"
    LEAD = "lead"
    VIEWER = "viewer"


ROLE_HIERARCHY: dict[Role, int] = {
    Role.ADMIN: 40,
    Role.LEAD: 30,
    Role.MODERATOR: 20,
    Role.VIEWER: 10,
}


# ── Token / User Models ─────────────────────────────────────────────


class TokenPayload(BaseModel):
    """Decoded JWT payload relevant to VidSafe."""

    user_id: str
    org_id: str
    role: Role
    email: str | None = None


class ApiKeyPayload(BaseModel):
    """Validated API key metadata."""

    org_id: str
    key_id: str


# ── JWT Helpers ──────────────────────────────────────────────────────


def decode_jwt(
    token: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Decode and validate a JWT, returning the raw claims dict.

    Raises UnauthorizedError on any failure (expired, invalid, etc.).
    """
    _settings = settings or get_settings()
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            _settings.jwt_secret,
            algorithms=[_settings.jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError(message="Token has expired.")
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError(
            message="Invalid authentication token.",
            details={"reason": str(exc)},
        )


def _extract_token_payload(claims: dict[str, Any]) -> TokenPayload:
    """Map raw JWT claims to a typed TokenPayload."""
    user_id = claims.get("sub")
    if not user_id:
        raise UnauthorizedError(message="Token missing subject claim.")

    app_metadata: dict[str, Any] = claims.get("app_metadata", {})
    org_id = app_metadata.get("org_id", claims.get("org_id", ""))
    role_str = app_metadata.get("role", claims.get("role", "viewer"))

    try:
        role = Role(role_str)
    except ValueError:
        role = Role.VIEWER

    return TokenPayload(
        user_id=user_id,
        org_id=org_id,
        role=role,
        email=claims.get("email"),
    )


# ── API Key Helpers ──────────────────────────────────────────────────


_API_KEY_PREFIX = "vs_"


def generate_api_key() -> tuple[str, str]:
    """Generate a new API key and its hash.

    Returns (raw_key, hashed_key). Store hashed_key in DB; return raw_key
    to the user exactly once.
    """
    raw = _API_KEY_PREFIX + secrets.token_urlsafe(32)
    hashed = hash_api_key(raw)
    return raw, hashed


def hash_api_key(raw_key: str) -> str:
    """One-way SHA-256 hash of an API key for storage."""
    return hashlib.sha256(raw_key.encode()).hexdigest()


def verify_api_key_hash(raw_key: str, stored_hash: str) -> bool:
    """Constant-time comparison of a raw key against a stored hash."""
    return hmac.compare_digest(hash_api_key(raw_key), stored_hash)


async def verify_api_key(
    key: str,
    *,
    lookup_fn: Any | None = None,
) -> ApiKeyPayload:
    """Validate an API key against the database.

    ``lookup_fn`` should be an async callable that accepts a key hash and
    returns a dict with ``org_id`` and ``key_id``, or ``None``.  When the
    repository layer is wired in, inject it via dependency override.

    For now this raises UnauthorizedError if no lookup function is provided
    (the route layer is responsible for injecting the repo).
    """
    if not key.startswith(_API_KEY_PREFIX):
        raise UnauthorizedError(message="Invalid API key format.")

    if lookup_fn is None:
        raise UnauthorizedError(message="API key authentication not configured.")

    hashed = hash_api_key(key)
    record = await lookup_fn(hashed)
    if record is None:
        raise UnauthorizedError(message="Invalid or revoked API key.")

    return ApiKeyPayload(org_id=record["org_id"], key_id=record["key_id"])


# ── FastAPI Dependencies ─────────────────────────────────────────────


def _bearer_token(authorization: Annotated[str | None, Header()] = None) -> str:
    """Extract Bearer token from Authorization header."""
    if not authorization:
        raise UnauthorizedError(message="Authorization header is required.")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise UnauthorizedError(message="Invalid authorization scheme. Use: Bearer <token>.")
    return token


async def get_current_user(
    token: Annotated[str, Depends(_bearer_token)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenPayload:
    """Dependency — returns the authenticated user from JWT."""
    claims = decode_jwt(token, settings)
    return _extract_token_payload(claims)


async def get_current_org(
    user: Annotated[TokenPayload, Depends(get_current_user)],
) -> str:
    """Dependency — returns the organization_id for the current user."""
    if not user.org_id:
        raise ForbiddenError(message="User is not associated with an organization.")
    return user.org_id


def require_role(allowed_roles: list[str]):
    """Dependency factory — restrict endpoint to specific roles.

    Usage::

        @router.post("/policies", dependencies=[Depends(require_role(["admin", "lead"]))])

    Checks that the authenticated user's role is in the allowed set.
    """

    async def _check(
        user: Annotated[TokenPayload, Depends(get_current_user)],
    ) -> TokenPayload:
        if user.role not in allowed_roles:
            raise ForbiddenError(
                message=f"Role '{user.role}' is not authorized for this action.",
                details={"required_roles": allowed_roles, "current_role": user.role},
            )
        return user

    return _check


def require_minimum_role(minimum: Role):
    """Dependency factory — restrict endpoint to a minimum role level.

    Usage::

        @router.delete("/videos/{id}", dependencies=[Depends(require_minimum_role(Role.LEAD))])
    """

    async def _check(
        user: Annotated[TokenPayload, Depends(get_current_user)],
    ) -> TokenPayload:
        user_level = ROLE_HIERARCHY.get(user.role, 0)
        required_level = ROLE_HIERARCHY.get(minimum, 0)
        if user_level < required_level:
            raise ForbiddenError(
                message=f"Minimum role '{minimum}' required.",
                details={"minimum_role": minimum, "current_role": user.role},
            )
        return user

    return _check


async def get_auth_context(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> TokenPayload | ApiKeyPayload:
    """Unified auth dependency — accepts either JWT or API key.

    Prefers JWT when both are provided.  Sets ``request.state.org_id``
    as a side effect for downstream middleware / logging.
    """
    if authorization:
        token = _bearer_token(authorization)
        settings = get_settings()
        claims = decode_jwt(token, settings)
        payload = _extract_token_payload(claims)
        request.state.org_id = payload.org_id
        request.state.user_id = payload.user_id
        return payload

    if x_api_key:
        # API key lookup requires repository — will be wired at app startup
        lookup_fn = getattr(request.app.state, "api_key_lookup_fn", None)
        api_payload = await verify_api_key(x_api_key, lookup_fn=lookup_fn)
        request.state.org_id = api_payload.org_id
        request.state.user_id = None
        return api_payload

    raise UnauthorizedError(
        message="Provide an Authorization header (Bearer token) or X-API-Key header."
    )
