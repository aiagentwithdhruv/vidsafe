"""Supabase client integration for VidSafe.

Provides a cached Supabase client initialized with the service-role key
and a helper to set RLS tenant context per request.
"""

from __future__ import annotations

from functools import lru_cache

import structlog
from supabase import Client, create_client

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    """Return a cached Supabase client using the service-role key.

    The service-role key bypasses RLS — callers MUST set tenant context
    via ``set_tenant_context`` before executing tenant-scoped queries.
    """
    settings = get_settings()

    if not settings.supabase_url or not settings.supabase_service_role_key:
        logger.error("supabase_credentials_missing")
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set"
        )

    client = create_client(
        settings.supabase_url,
        settings.supabase_service_role_key,
    )
    logger.info("supabase_client_initialized", url=settings.supabase_url)
    return client


def set_tenant_context(client: Client, org_id: str) -> None:
    """Set the current tenant (organization) context for RLS policies.

    This executes ``set_config('app.current_org_id', ...)`` so that
    Postgres RLS policies referencing ``current_setting('app.current_org_id')``
    scope results to the correct organization.
    """
    try:
        client.postgrest.rpc(
            "set_config",
            {"setting": "app.current_org_id", "value": str(org_id)},
        ).execute()
        logger.debug("tenant_context_set", org_id=org_id)
    except Exception:
        logger.exception("tenant_context_set_failed", org_id=org_id)
        raise
