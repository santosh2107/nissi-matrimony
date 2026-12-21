from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check_returns_standard_envelope() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["error"] is None
    assert body["data"]["database"] == "up"
    assert body["data"]["cache"] == "up"


def test_unknown_route_returns_standard_error_envelope() -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "HTTP_ERROR"
