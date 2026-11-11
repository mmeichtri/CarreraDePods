import os

import pytest
from fastapi.testclient import TestClient

TEST_API_KEY = "test-api-key-1234567890"
os.environ["PODS_API_KEY"] = TEST_API_KEY

from app.api.dependencies import get_repository  # noqa: E402
from app.main import app  # noqa: E402
from app.repositories.memory import InMemoryReadingRepository  # noqa: E402


@pytest.fixture
def anonymous_client():
    """Cliente sin API key, para probar la autenticación."""
    repository = InMemoryReadingRepository()
    app.dependency_overrides[get_repository] = lambda: repository
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def client(anonymous_client):
    """Cliente que manda la API key en todas las requests."""
    anonymous_client.headers["X-API-Key"] = TEST_API_KEY
    return anonymous_client
