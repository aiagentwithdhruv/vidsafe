"""Pytest configuration and shared fixtures."""

import os

# Set test environment before any imports
os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["SUPABASE_URL"] = "http://localhost:54321"
os.environ["SUPABASE_ANON_KEY"] = "test-anon-key"
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = "test-service-role-key"
os.environ["DATABASE_URL"] = "postgresql://test:test@localhost:5432/test"
os.environ["REDIS_URL"] = "redis://localhost:6379/1"
os.environ["OPENAI_API_KEY"] = "sk-test"
os.environ["ANTHROPIC_API_KEY"] = "sk-ant-test"
os.environ["AWS_ACCESS_KEY_ID"] = "test"
os.environ["AWS_SECRET_ACCESS_KEY"] = "test"
os.environ["AWS_S3_BUCKET_VIDEOS"] = "test-videos"
os.environ["AWS_S3_BUCKET_FRAMES"] = "test-frames"

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def app():
    """Create FastAPI app for testing."""
    from app.main import app
    return app


@pytest.fixture
def client(app):
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def auth_headers():
    """Create authenticated headers with test JWT."""
    import jwt
    token = jwt.encode(
        {
            "sub": "test-user-id",
            "organization_id": "test-org-id",
            "role": "admin",
            "email": "admin@test.com",
        },
        "test-secret-key",
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def moderator_headers():
    """Create moderator auth headers."""
    import jwt
    token = jwt.encode(
        {
            "sub": "test-moderator-id",
            "organization_id": "test-org-id",
            "role": "moderator",
            "email": "mod@test.com",
        },
        "test-secret-key",
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}
