"""Policy management service.

Handles CRUD, versioning, activation, and dry-run testing of
moderation policies.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.core.exceptions import DuplicateError, NotFoundError, ValidationError
from app.repositories.decision_repo import DecisionRepo
from app.repositories.fusion_repo import FusionRepo
from app.repositories.policy_repo import PolicyRepo

logger = structlog.get_logger(__name__)


class PolicyService:
    """Business logic for moderation policy lifecycle."""

    def __init__(
        self,
        policy_repo: PolicyRepo | None = None,
        decision_repo: DecisionRepo | None = None,
        fusion_repo: FusionRepo | None = None,
    ) -> None:
        self._policy_repo = policy_repo or PolicyRepo()
        self._decision_repo = decision_repo or DecisionRepo()
        self._fusion_repo = fusion_repo or FusionRepo()

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    async def create_policy(self, org_id: str, data: dict) -> dict:
        """Create a new policy with auto-incremented version.

        Parameters
        ----------
        org_id:
            Tenant organization ID.
        data:
            Validated policy data (name, thresholds, etc.).

        Returns
        -------
        dict with the newly created policy record.
        """
        log = logger.bind(org_id=org_id)

        # Compute next version number
        existing_policies = await self._policy_repo.list(org_id)
        max_version = 0
        for p in existing_policies:
            v = p.get("version", 0)
            if v > max_version:
                max_version = v

        next_version = max_version + 1

        policy_data = {
            "name": data["name"],
            "version": next_version,
            "status": "draft",
            "thresholds": data.get("thresholds", {}),
            "auto_moderate_confidence": data.get("auto_moderate_confidence", 0.95),
            "keyword_blocklist": data.get("keyword_blocklist", []),
            "keyword_allowlist": data.get("keyword_allowlist", []),
            "enabled_categories": data.get("enabled_categories", []),
        }

        policy = await self._policy_repo.create(org_id, policy_data)
        if not policy:
            raise ValidationError(message="Failed to create policy.")

        log.info(
            "policy_created",
            policy_id=policy["id"],
            version=next_version,
        )
        return policy

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_policy(self, org_id: str, policy_id: str) -> dict:
        """Fetch a single policy by ID.

        Raises
        ------
        NotFoundError
            If the policy does not exist for this organization.
        """
        policy = await self._policy_repo.get_by_id(org_id, policy_id)
        if not policy:
            raise NotFoundError(
                message="Policy not found.",
                details={"policy_id": policy_id},
            )
        return policy

    async def list_policies(self, org_id: str) -> list[dict]:
        """Return all policies for the organization, ordered by version."""
        return await self._policy_repo.list(org_id)

    # ------------------------------------------------------------------
    # Activate
    # ------------------------------------------------------------------

    async def activate_policy(self, org_id: str, policy_id: str) -> dict:
        """Activate a policy, archiving the currently active one.

        Only one policy can be active per organization at a time.

        Raises
        ------
        NotFoundError
            If the policy does not exist.
        ValidationError
            If the policy is already active or archived.
        """
        log = logger.bind(org_id=org_id, policy_id=policy_id)

        policy = await self._policy_repo.get_by_id(org_id, policy_id)
        if not policy:
            raise NotFoundError(
                message="Policy not found.",
                details={"policy_id": policy_id},
            )

        if policy.get("status") == "active":
            raise ValidationError(
                message="Policy is already active.",
                details={"policy_id": policy_id},
            )

        if policy.get("status") == "archived":
            raise ValidationError(
                message="Cannot activate an archived policy. Create a new version instead.",
                details={"policy_id": policy_id},
            )

        # Archive the currently active policy (if any)
        current_active = await self._policy_repo.get_active(org_id)
        if current_active:
            await self._policy_repo.update(
                org_id,
                current_active["id"],
                {"status": "archived"},
            )
            log.info("previous_policy_archived", previous_id=current_active["id"])

        # Activate the new policy
        now = datetime.now(timezone.utc).isoformat()
        updated = await self._policy_repo.update(
            org_id,
            policy_id,
            {"status": "active", "activated_at": now},
        )

        log.info("policy_activated", version=policy.get("version"))
        return updated or policy

    # ------------------------------------------------------------------
    # Dry run
    # ------------------------------------------------------------------

    async def dry_run(
        self,
        org_id: str,
        policy_id: str,
        count: int = 100,
    ) -> dict:
        """Test a policy against recent videos without applying it.

        Simulates applying the given policy's thresholds against
        existing fusion results to show what decisions *would* change.

        Parameters
        ----------
        org_id:
            Tenant organization ID.
        policy_id:
            The policy to test.
        count:
            Number of recent videos to test against (1-1000).

        Returns
        -------
        dict with videos_tested, would_approve, would_flag,
        would_restrict, would_remove, changes_from_current.
        """
        log = logger.bind(org_id=org_id, policy_id=policy_id)

        policy = await self._policy_repo.get_by_id(org_id, policy_id)
        if not policy:
            raise NotFoundError(
                message="Policy not found.",
                details={"policy_id": policy_id},
            )

        thresholds: dict[str, float] = policy.get("thresholds", {})
        auto_confidence: float = policy.get("auto_moderate_confidence", 0.95)
        enabled_categories: list[str] = policy.get("enabled_categories", [])

        # Fetch recent decisions with their videos
        decisions, _ = await self._decision_repo.list(org_id, limit=count)

        results = {
            "videos_tested": 0,
            "would_approve": 0,
            "would_flag": 0,
            "would_restrict": 0,
            "would_remove": 0,
            "changes_from_current": 0,
        }

        for decision in decisions:
            video_id = decision.get("video_id")
            if not video_id:
                continue

            fusion = await self._fusion_repo.get_by_video_id(org_id, video_id)
            if not fusion:
                continue

            results["videos_tested"] += 1
            combined_scores = fusion.get("combined_scores", {})
            combined_confidence = fusion.get("combined_confidence", 0.0)

            # Simulate policy application
            violated = []
            max_score = 0.0
            for cat in enabled_categories:
                score = combined_scores.get(cat, 0.0)
                threshold = thresholds.get(cat, 1.0)
                if score >= threshold:
                    violated.append(cat)
                    max_score = max(max_score, score)

            if not violated:
                simulated_action = "approve"
            elif combined_confidence >= auto_confidence:
                simulated_action = "remove" if max_score >= 0.9 else "restrict"
            else:
                simulated_action = "flag_for_review"

            # Tally results
            action_key = {
                "approve": "would_approve",
                "flag_for_review": "would_flag",
                "restrict": "would_restrict",
                "remove": "would_remove",
            }.get(simulated_action, "would_flag")
            results[action_key] += 1

            # Check if this differs from the actual decision
            actual_action = decision.get("action", "")
            if simulated_action != actual_action:
                results["changes_from_current"] += 1

        log.info(
            "policy_dry_run_complete",
            videos_tested=results["videos_tested"],
            changes=results["changes_from_current"],
        )

        return results
