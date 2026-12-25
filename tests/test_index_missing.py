from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from copilot.api.app import _default_rag_dependencies, app, get_rag_dependencies


@pytest.fixture
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setenv("LOCAL_INDEX_PATH", str(tmp_path / "index.json"))
    previous = app.dependency_overrides.pop(get_rag_dependencies, None)
    _default_rag_dependencies.cache_clear()
    try:
        yield TestClient(app)
    finally:
        _default_rag_dependencies.cache_clear()
        if previous is not None:
            app.dependency_overrides[get_rag_dependencies] = previous


def test_chat_returns_503_when_index_missing(client: TestClient) -> None:
    response = client.post("/api/chat", json={"question": "How do I check reservations?"})

    assert response.status_code == 503
    assert "Search index is missing" in response.json()["detail"]


def test_health_reports_index_missing(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "index": "missing"}


def test_health_reports_index_ok_when_file_exists(client: TestClient, tmp_path) -> None:
    (tmp_path / "index.json").write_text("{}", encoding="utf-8")

    response = client.get("/api/health")

    assert response.json() == {"status": "ok", "index": "ok"}
