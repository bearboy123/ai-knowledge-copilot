import asyncio
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from copilot.api.app import app, get_search_components
from copilot.embeddings.fake import FakeEmbedder
from copilot.store.base import StoredChunk
from copilot.store.local import LocalJsonStore


@pytest.fixture
def indexed_client() -> Iterator[TestClient]:
    embedder = FakeEmbedder()
    text = "Resolve an ERR_BOOKING_409 conflict by checking overlapping reservations."
    store = LocalJsonStore("unused.json")
    vector = asyncio.run(embedder.embed([text]))[0]
    asyncio.run(
        store.upsert(
            [
                StoredChunk(
                    chunk_id="booking-conflicts.md#0",
                    path="booking-conflicts.md",
                    title="Booking Conflicts",
                    heading="Conflict checks",
                    text=text,
                    vector=vector,
                )
            ]
        )
    )
    previous = app.dependency_overrides.get(get_search_components)
    app.dependency_overrides[get_search_components] = lambda: (embedder, store)
    try:
        yield TestClient(app)
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_search_components, None)
        else:
            app.dependency_overrides[get_search_components] = previous


def test_search_returns_indexed_results(indexed_client: TestClient) -> None:
    response = indexed_client.post("/api/search", json={"query": "ERR_BOOKING_409"})

    assert response.status_code == 200
    results = response.json()
    assert results[0].keys() == {
        "id",
        "title",
        "path",
        "heading",
        "text",
        "score",
    }
    assert {key: results[0][key] for key in results[0] if key != "score"} == {
        "id": "booking-conflicts.md#0",
        "title": "Booking Conflicts",
        "path": "booking-conflicts.md",
        "heading": "Conflict checks",
        "text": "Resolve an ERR_BOOKING_409 conflict by checking overlapping reservations.",
    }
    assert results[0]["score"] == pytest.approx(results[0]["score"])
    assert results[0]["score"] > 0.0


def test_search_rejects_empty_query(indexed_client: TestClient) -> None:
    response = indexed_client.post("/api/search", json={"query": ""})
    assert response.status_code == 422


def test_search_rejects_non_positive_top_k(indexed_client: TestClient) -> None:
    response = indexed_client.post("/api/search", json={"query": "booking", "top_k": 0})
    assert response.status_code == 422


def test_search_rejects_query_over_2000_characters(indexed_client: TestClient) -> None:
    response = indexed_client.post("/api/search", json={"query": "a" * 2001})
    assert response.status_code == 422


def test_search_accepts_query_at_2000_characters(indexed_client: TestClient) -> None:
    response = indexed_client.post("/api/search", json={"query": "a" * 2000})
    assert response.status_code == 200


def test_search_rejects_top_k_over_20(indexed_client: TestClient) -> None:
    response = indexed_client.post("/api/search", json={"query": "booking", "top_k": 21})
    assert response.status_code == 422


def test_search_accepts_top_k_of_20(indexed_client: TestClient) -> None:
    response = indexed_client.post("/api/search", json={"query": "booking", "top_k": 20})
    assert response.status_code == 200


def test_search_returns_503_for_empty_store() -> None:
    embedder = FakeEmbedder()
    store = LocalJsonStore("unused.json")
    previous = app.dependency_overrides.get(get_search_components)
    app.dependency_overrides[get_search_components] = lambda: (embedder, store)
    try:
        response = TestClient(app).post("/api/search", json={"query": "booking"})
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_search_components, None)
        else:
            app.dependency_overrides[get_search_components] = previous

    assert response.status_code == 503
