"""
VidSafe — Review queue routes (moderation dashboard).

GET  /reviews                List items in review queue.
GET  /reviews/{id}           Get review item with full evidence.
POST /reviews/{id}/decision  Submit moderation decision.
POST /reviews/bulk-decision  Bulk moderation decision (up to 50 items).
GET  /reviews/stats          Queue statistics.
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query

from app.core.security import Role, TokenPayload, require_role
from app.schemas.common import ApiResponse
from app.schemas.review import (
    BulkDecisionRequest,
    ReviewDecisionRequest,
    ReviewDecisionResponse,
    ReviewItem,
    ReviewListResponse,
    ReviewStats,
)
from app.services.review_service import ReviewService

router = APIRouter(prefix="/reviews", tags=["reviews"])
logger = structlog.get_logger(__name__)

# Minimum role: moderator (moderator, lead, admin all have access)
_moderator_dep = require_role(["moderator", "lead", "admin"])


def _get_review_service() -> ReviewService:
    return ReviewService()


@router.get("", response_model=ApiResponse[ReviewListResponse])
async def list_reviews(
    user: Annotated[TokenPayload, Depends(_moderator_dep)],
    service: Annotated[ReviewService, Depends(_get_review_service)],
    severity: str | None = Query(default=None, description="Filter by severity"),
    category: str | None = Query(default=None, description="Filter by category"),
    status: str | None = Query(default=None, description="Filter by review status"),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    """List items in the review queue, sorted by severity."""
    logger.info("reviews_list", org_id=user.org_id, user_id=user.user_id)
    result = await service.list_reviews(
        org_id=user.org_id,
        severity=severity,
        category=category,
        status=status,
        cursor=cursor,
        limit=limit,
    )
    return {"data": result, "error": None, "message": "Reviews retrieved"}


@router.get("/stats", response_model=ApiResponse[ReviewStats])
async def get_review_stats(
    user: Annotated[TokenPayload, Depends(_moderator_dep)],
    service: Annotated[ReviewService, Depends(_get_review_service)],
) -> dict:
    """Queue statistics — pending count, average wait time, by category."""
    result = await service.get_stats(user.org_id)
    return {"data": result, "error": None, "message": "Review stats retrieved"}


@router.get("/{review_id}", response_model=ApiResponse[ReviewItem])
async def get_review(
    review_id: str,
    user: Annotated[TokenPayload, Depends(_moderator_dep)],
    service: Annotated[ReviewService, Depends(_get_review_service)],
) -> dict:
    """Get a single review item with full evidence."""
    result = await service.get_review(user.org_id, review_id)
    return {"data": result, "error": None, "message": "Review retrieved"}


@router.post(
    "/{review_id}/decision",
    response_model=ApiResponse[ReviewDecisionResponse],
)
async def submit_decision(
    review_id: str,
    body: ReviewDecisionRequest,
    user: Annotated[TokenPayload, Depends(_moderator_dep)],
    service: Annotated[ReviewService, Depends(_get_review_service)],
) -> dict:
    """Submit a moderation decision for a review item."""
    logger.info(
        "review_decision",
        org_id=user.org_id,
        review_id=review_id,
        action=body.action,
        user_id=user.user_id,
    )
    result = await service.submit_decision(
        org_id=user.org_id,
        review_id=review_id,
        user_id=user.user_id,
        action=body.action,
        reasoning=body.reasoning,
        categories_override=body.categories_override,
    )
    return {"data": result, "error": None, "message": "Decision submitted"}


@router.post(
    "/bulk-decision",
    response_model=ApiResponse[list[ReviewDecisionResponse]],
)
async def submit_bulk_decision(
    body: BulkDecisionRequest,
    user: Annotated[TokenPayload, Depends(_moderator_dep)],
    service: Annotated[ReviewService, Depends(_get_review_service)],
) -> dict:
    """Bulk moderation decision for up to 50 review items."""
    logger.info(
        "review_bulk_decision",
        org_id=user.org_id,
        count=len(body.review_ids),
        action=body.action,
        user_id=user.user_id,
    )
    results = await service.submit_bulk_decision(
        org_id=user.org_id,
        review_ids=body.review_ids,
        user_id=user.user_id,
        action=body.action,
        reasoning=body.reasoning,
    )
    return {"data": results, "error": None, "message": "Bulk decision submitted"}
