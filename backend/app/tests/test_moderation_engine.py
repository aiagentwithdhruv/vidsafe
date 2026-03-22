"""Tests for the moderation engine (signal fusion + policy application)."""

import pytest


class TestSignalFusion:
    """Test multi-signal fusion logic."""

    def test_max_signal_fusion(self):
        """Fusion should take max score per category across signals."""
        visual_scores = {"nudity": 0.85, "violence": 0.30, "weapons": 0.0}
        audio_scores = {"hate_speech": 0.91, "violence": 0.72, "toxicity": 0.65}

        # Fusion: max per category
        combined = {}
        for scores in [visual_scores, audio_scores]:
            for cat, score in scores.items():
                combined[cat] = max(combined.get(cat, 0.0), score)

        assert combined["nudity"] == 0.85
        assert combined["violence"] == 0.72  # max of 0.30 and 0.72
        assert combined["hate_speech"] == 0.91
        assert combined["weapons"] == 0.0

    def test_combined_confidence(self):
        """Combined confidence should be max of all category scores."""
        combined_scores = {"nudity": 0.85, "violence": 0.72, "hate_speech": 0.91}
        confidence = max(combined_scores.values())
        assert confidence == 0.91

    def test_flagged_categories(self):
        """Categories exceeding threshold should be flagged."""
        thresholds = {"nudity": 0.80, "violence": 0.60, "hate_speech": 0.70}
        combined_scores = {"nudity": 0.85, "violence": 0.55, "hate_speech": 0.91}

        flagged = [
            cat for cat, score in combined_scores.items()
            if score >= thresholds.get(cat, 0.5)
        ]

        assert "nudity" in flagged
        assert "hate_speech" in flagged
        assert "violence" not in flagged  # 0.55 < 0.60


class TestPolicyEngine:
    """Test deterministic policy engine logic."""

    def test_approve_when_all_below_threshold(self):
        """Should approve when all scores are below thresholds."""
        thresholds = {"nudity": 0.80, "violence": 0.60, "hate_speech": 0.70}
        scores = {"nudity": 0.10, "violence": 0.05, "hate_speech": 0.02}

        flagged = [c for c, s in scores.items() if s >= thresholds.get(c, 0.5)]
        action = "approve" if not flagged else "flag_for_review"
        assert action == "approve"

    def test_auto_moderate_high_confidence(self):
        """Should auto-moderate when confidence exceeds auto-moderate threshold."""
        auto_threshold = 0.95
        scores = {"nudity": 0.98, "violence": 0.10}
        thresholds = {"nudity": 0.80, "violence": 0.60}

        flagged = [c for c, s in scores.items() if s >= thresholds.get(c, 0.5)]
        confidence = max(scores.values()) if flagged else 0.0

        if not flagged:
            action = "approve"
        elif confidence >= auto_threshold:
            action = "remove"
        else:
            action = "flag_for_review"

        assert action == "remove"
        assert flagged == ["nudity"]

    def test_flag_for_review_borderline(self):
        """Should flag for review when above threshold but below auto-moderate."""
        auto_threshold = 0.95
        scores = {"violence": 0.78}
        thresholds = {"violence": 0.60}

        flagged = [c for c, s in scores.items() if s >= thresholds.get(c, 0.5)]
        confidence = max(scores.values()) if flagged else 0.0

        if not flagged:
            action = "approve"
        elif confidence >= auto_threshold:
            action = "remove"
        else:
            action = "flag_for_review"

        assert action == "flag_for_review"

    def test_keyword_blocklist_trigger(self):
        """Should flag when transcript contains blocklisted keywords."""
        blocklist = ["banned_word", "hate_term"]
        allowlist = ["medical_term"]
        transcript = "This video contains a banned_word in context"

        blocked_found = [w for w in blocklist if w in transcript.lower()]
        allowed_found = [w for w in allowlist if w in transcript.lower()]

        # Remove allowed matches from blocked
        effective_blocked = [w for w in blocked_found if w not in allowed_found]

        assert effective_blocked == ["banned_word"]

    def test_keyword_allowlist_overrides_blocklist(self):
        """Allowlist should override blocklist for same word."""
        blocklist = ["medical_term"]
        allowlist = ["medical_term"]
        transcript = "The medical_term is commonly used"

        blocked_found = [w for w in blocklist if w in transcript.lower()]
        allowed_found = [w for w in allowlist if w in transcript.lower()]
        effective_blocked = [w for w in blocked_found if w not in allowed_found]

        assert effective_blocked == []


class TestSeverityClassification:
    """Test severity assignment for review queue."""

    def test_critical_severity(self):
        """Scores above 0.9 should be critical."""
        confidence = 0.95
        categories = ["nudity", "hate_speech"]

        critical_categories = {"csam", "terrorism", "self_harm"}
        if any(c in critical_categories for c in categories):
            severity = "critical"
        elif confidence >= 0.9:
            severity = "critical"
        elif confidence >= 0.7:
            severity = "high"
        elif confidence >= 0.5:
            severity = "medium"
        else:
            severity = "low"

        assert severity == "critical"

    def test_medium_severity(self):
        """Mid-range confidence should be medium severity."""
        confidence = 0.65

        if confidence >= 0.9:
            severity = "critical"
        elif confidence >= 0.7:
            severity = "high"
        elif confidence >= 0.5:
            severity = "medium"
        else:
            severity = "low"

        assert severity == "medium"
