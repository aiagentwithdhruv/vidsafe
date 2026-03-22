"""Moderation / policy engine service.

Applies tenant-specific policies to fusion results and produces a
deterministic moderation decision. Handles auto-moderation, human
review queue routing, keyword blocklist checks, and webhook triggers.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.core.exceptions import NotFoundError, ProcessingError
from app.repositories.audio_result_repo import AudioResultRepo
from app.repositories.decision_repo import DecisionRepo
from app.repositories.fusion_repo import FusionRepo
from app.repositories.policy_repo import PolicyRepo
from app.repositories.review_repo import ReviewRepo
from app.services.webhook_service import WebhookService

logger = structlog.get_logger(__name__)


class ModerationService:
    """Deterministic policy engine for moderation decisions."""

    def __init__(
        self,
        decision_repo: DecisionRepo | None = None,
        fusion_repo: FusionRepo | None = None,
        policy_repo: PolicyRepo | None = None,
        review_repo: ReviewRepo | None = None,
        audio_result_repo: AudioResultRepo | None = None,
        webhook_service: WebhookService | None = None,
    ) -> None:
        self._decision_repo = decision_repo or DecisionRepo()
        self._fusion_repo = fusion_repo or FusionRepo()
        self._policy_repo = policy_repo or PolicyRepo()
        self._review_repo = review_repo or ReviewRepo()
        self._audio_repo = audio_result_repo or AudioResultRepo()
        self._webhook_service = webhook_service or WebhookService()

    async def apply_policy(
        self,
        video_id: str,
        org_id: str,
    ) -> dict:
        """Apply the active moderation policy to a video's fusion results.

        Decision logic (deterministic):
        1. Load fusion results and the active policy for the org.
        2. Check keyword blocklist against the audio transcript.
        3. Compare combined scores against policy thresholds.
        4. If all scores below thresholds -> approve.
        5. If any score above threshold AND confidence > auto_moderate_threshold
           -> auto-decide (restrict or remove based on severity).
        6. Otherwise -> flag_for_review (create review queue item).

        Parameters
        ----------
        video_id:
            UUID of the video.
        org_id:
            Tenant organization ID.

        Returns
        -------
        dict with the moderation decision record.

        Raises
        ------
        NotFoundError
            If fusion results or active policy not found.
        """
        log = logger.bind(video_id=video_id, org_id=org_id)

        # -- Load fusion results --
        fusion = await self._fusion_repo.get_by_video_id(org_id, video_id)
        if not fusion:
            raise NotFoundError(
                message="Fusion results not found. Run signal fusion first.",
                details={"video_id": video_id},
            )

        combined_scores: dict[str, float] = fusion.get("combined_scores", {})
        combined_confidence: float = fusion.get("combined_confidence", 0.0)

        # -- Load active policy --
        policy = await self._policy_repo.get_active(org_id)
        if not policy:
            raise NotFoundError(
                message="No active moderation policy found for organization.",
                details={"org_id": org_id},
            )

        thresholds: dict[str, float] = policy.get("thresholds", {})
        auto_moderate_threshold: float = policy.get("auto_moderate_confidence", 0.95)
        keyword_blocklist: list[str] = policy.get("keyword_blocklist", [])
        enabled_categories: list[str] = policy.get("enabled_categories", [])
        policy_id: str = policy["id"]
        policy_version: int = policy.get("version", 1)

        # -- Keyword blocklist check --
        blocklist_hit = False
        blocklist_categories: list[str] = []
        if keyword_blocklist:
            audio_result = await self._audio_repo.get_by_video_id(org_id, video_id)
            transcript = (audio_result or {}).get("transcript", "")
            if transcript:
                blocklist_hit, blocklist_categories = self._check_blocklist(
                    transcript, keyword_blocklist
                )
                if blocklist_hit:
                    log.info(
                        "keyword_blocklist_hit",
                        matched_count=len(blocklist_categories),
                    )

        # -- Apply thresholds --
        violated_categories: list[str] = []
        max_violation_score = 0.0

        for category in enabled_categories:
            score = combined_scores.get(category, 0.0)
            threshold = thresholds.get(category, 1.0)  # Default: never trigger

            if score >= threshold:
                violated_categories.append(category)
                if score > max_violation_score:
                    max_violation_score = score

        # Add blocklist violations
        if blocklist_hit:
            for cat in blocklist_categories:
                if cat not in violated_categories:
                    violated_categories.append(cat)
            max_violation_score = max(max_violation_score, 1.0)

        # -- Determine action --
        if not violated_categories:
            action = "approve"
            reasoning = "All scores below policy thresholds."
            auto_moderated = True
        elif combined_confidence >= auto_moderate_threshold or blocklist_hit:
            # High confidence or blocklist hit -> auto-decide
            if max_violation_score >= 0.9 or blocklist_hit:
                action = "remove"
                reasoning = self._build_reasoning(
                    violated_categories, combined_scores, blocklist_hit
                )
            else:
                action = "restrict"
                reasoning = self._build_reasoning(
                    violated_categories, combined_scores, blocklist_hit
                )
            auto_moderated = True
        else:
            action = "flag_for_review"
            reasoning = (
                f"Scores exceed thresholds but confidence ({combined_confidence:.2f}) "
                f"is below auto-moderation threshold ({auto_moderate_threshold:.2f}). "
                f"Categories: {', '.join(violated_categories)}."
            )
            auto_moderated = False

        # -- Store decision --
        decision_data = {
            "video_id": video_id,
            "action": action,
            "confidence": combined_confidence,
            "auto_moderated": auto_moderated,
            "categories": violated_categories,
            "reasoning": reasoning,
            "policy_id": policy_id,
            "policy_version": policy_version,
            "decided_by": None,  # Auto-moderated: no human
            "decided_at": datetime.now(timezone.utc).isoformat(),
        }

        try:
            decision = await self._decision_repo.create(org_id, decision_data)
        except Exception:
            log.exception("decision_storage_failed")
            raise ProcessingError(message="Failed to store moderation decision.")

        # -- Create review queue item if flagged --
        if action == "flag_for_review":
            try:
                severity = self._compute_severity(max_violation_score)
                await self._review_repo.create(org_id, {
                    "video_id": video_id,
                    "severity": severity,
                    "categories": violated_categories,
                    "confidence": combined_confidence,
                    "status": "pending",
                })
                log.info("review_queue_item_created", severity=severity)
            except Exception:
                log.exception("review_queue_creation_failed")
                # Non-fatal: decision was already stored

        # -- Trigger webhook --
        try:
            await self._webhook_service.deliver_event(
                org_id=org_id,
                event="video.decision_made",
                payload={
                    "video_id": video_id,
                    "action": action,
                    "confidence": combined_confidence,
                    "categories": violated_categories,
                    "auto_moderated": auto_moderated,
                    "policy_version": policy_version,
                    "decided_at": decision_data["decided_at"],
                },
            )
        except Exception:
            log.exception("webhook_delivery_failed")
            # Non-fatal: decision was already stored

        log.info(
            "moderation_decision_made",
            action=action,
            auto_moderated=auto_moderated,
            violated_categories=violated_categories,
            confidence=combined_confidence,
        )

        return decision or decision_data

    @staticmethod
    def _check_blocklist(
        transcript: str,
        blocklist: list[str],
    ) -> tuple[bool, list[str]]:
        """Check transcript against keyword blocklist.

        Returns (hit: bool, matched_keywords: list[str]).
        Matching is case-insensitive substring search.
        """
        transcript_lower = transcript.lower()
        matched = [
            keyword for keyword in blocklist
            if keyword.lower() in transcript_lower
        ]
        return bool(matched), matched

    @staticmethod
    def _build_reasoning(
        categories: list[str],
        scores: dict[str, float],
        blocklist_hit: bool,
    ) -> str:
        """Build a human-readable reasoning string for the decision."""
        parts = []
        for cat in categories:
            score = scores.get(cat, 0.0)
            if score > 0:
                parts.append(f"{cat}: {score:.2f}")
            else:
                parts.append(cat)

        reasoning = f"Policy violations detected: {', '.join(parts)}."
        if blocklist_hit:
            reasoning += " Keyword blocklist match found."
        return reasoning

    @staticmethod
    def _compute_severity(max_score: float) -> str:
        """Map max violation score to review severity."""
        if max_score >= 0.9:
            return "critical"
        if max_score >= 0.7:
            return "high"
        if max_score >= 0.5:
            return "medium"
        return "low"
