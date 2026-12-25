from fastapi.testclient import TestClient

from copilot.api.app import app


def test_health_returns_ok() -> None:
    client = TestClient(app)

    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["index"] in {"ok", "missing"}
