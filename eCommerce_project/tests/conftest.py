import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """
    Fixture for creating a TestClient instance for testing FastAPI endpoints.
    This allows tests to make HTTP requests to the FastAPI application.
    """
    return TestClient(app)
