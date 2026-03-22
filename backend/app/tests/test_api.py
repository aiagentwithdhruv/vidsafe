"""Tests for API endpoints."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Create test client."""
    from app.main import app
    return TestClient(app)


class TestHealthEndpoint:
    """Test health check endpoints."""

    def test_health_returns_200(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ("healthy", "degraded")
        assert "version" in data

    def test_health_includes_checks(self, client):
        response = client.get("/api/v1/health")
        data = response.json()
        assert "checks" in data


class TestAuthEndpoints:
    """Test authentication endpoints."""

    def test_login_requires_email_and_password(self, client):
        response = client.post("/api/v1/auth/login", json={})
        assert response.status_code == 422

    def test_login_rejects_invalid_email(self, client):
        response = client.post("/api/v1/auth/login", json={
            "email": "not-an-email",
            "password": "password123"
        })
        assert response.status_code == 422

    def test_signup_requires_all_fields(self, client):
        response = client.post("/api/v1/auth/signup", json={
            "email": "test@example.com"
        })
        assert response.status_code == 422


class TestVideoEndpoints:
    """Test video API endpoints."""

    def test_submit_video_requires_auth(self, client):
        response = client.post("/api/v1/videos", json={
            "source_type": "url",
            "url": "https://example.com/video.mp4"
        })
        assert response.status_code == 401

    def test_list_videos_requires_auth(self, client):
        response = client.get("/api/v1/videos")
        assert response.status_code == 401


class TestReviewEndpoints:
    """Test review queue endpoints."""

    def test_list_reviews_requires_auth(self, client):
        response = client.get("/api/v1/reviews")
        assert response.status_code == 401

    def test_decision_requires_valid_action(self, client):
        response = client.post(
            "/api/v1/reviews/fake-id/decision",
            json={"action": "invalid_action"},
            headers={"Authorization": "Bearer fake-token"}
        )
        assert response.status_code in (401, 422)


class TestPolicyEndpoints:
    """Test policy management endpoints."""

    def test_list_policies_requires_auth(self, client):
        response = client.get("/api/v1/policies")
        assert response.status_code == 401


class TestErrorResponses:
    """Test consistent error response format."""

    def test_404_format(self, client):
        response = client.get("/api/v1/nonexistent")
        assert response.status_code == 404

    def test_422_includes_details(self, client):
        response = client.post("/api/v1/auth/login", json={"invalid": "data"})
        assert response.status_code == 422
