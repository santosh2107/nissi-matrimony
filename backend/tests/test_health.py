import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError as RedisConnectionError

from app.cache.redis import get_redis
from app.main import app


class UnreachableRedis:
    async def ping(self) -> None:
        raise RedisConnectionError("unreachable")


@pytest.fixture
def cache_down(client: TestClient) -> None:
    app.dependency_overrides[get_redis] = lambda: UnreachableRedis()


@pytest.mark.parametrize("path", ["/api/v1/health", "/api/v1/health/ready"])
def test_health_endpoints_report_dependencies_up(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["error"] is None
    assert body["data"] == {"database": "up", "cache": "up"}


def test_health_stays_200_when_cache_is_down(client: TestClient, cache_down: None) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["data"] == {"database": "up", "cache": "down"}


def test_readiness_is_503_when_cache_is_down(client: TestClient, cache_down: None) -> None:
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert body["error"]["details"] == {"database": "up", "cache": "down"}


def test_unknown_route_returns_standard_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "HTTP_ERROR"
