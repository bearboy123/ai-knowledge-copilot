import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from copilot.api.app import app, get_api_key, get_rag_dependencies, get_search_components
from copilot.embeddings.fake import FakeEmbedder
from copilot.llm.fake import FakeLLM
from copilot.rag.pipeline import AnswerDependencies
from copilot.store.base import StoredChunk
from copilot.store.local import LocalJsonStore

KEY = "test-key-123"
TEXT = "Check overlapping reservations before changing a booking."
QUESTION = {"question": "How do I check overlapping reservations?"}


@pytest.fixture
def secured(tmp_path: Path) -> Iterator[TestClient]:
    embedder = FakeEmbedder()
    store = LocalJsonStore(tmp_path / "index.json")
    vector = asyncio.run(embedder.embed([TEXT]))[0]
    asyncio.run(
        store.upsert(
            [
                StoredChunk(
                    chunk_id="corpus/booking-conflicts.md#0",
                    path="corpus/booking-conflicts.md",
                    title="Booking Conflict Resolution",
                    heading="Conflict checks",
                    text=TEXT,
                    vector=vector,
                )
            ]
        )
    )
    deps = AnswerDependencies(embedder=embedder, store=store, llm=FakeLLM(), min_relevance=0.1)
    app.dependency_overrides[get_api_key] = lambda: KEY
    app.dependency_overrides[get_rag_dependencies] = lambda: deps
    app.dependency_overrides[get_search_components] = lambda: (embedder, store)
    yield TestClient(app)
    for dependency in (get_api_key, get_rag_dependencies, get_search_components):
        app.dependency_overrides.pop(dependency, None)


def test_chat_rejects_missing_key(secured: TestClient) -> None:
    response = secured.post("/api/chat", json=QUESTION)

    assert response.status_code == 401


def test_chat_rejects_wrong_key(secured: TestClient) -> None:
    response = secured.post("/api/chat", json=QUESTION, headers={"X-API-Key": "wrong"})

    assert response.status_code == 401


def test_chat_accepts_correct_key(secured: TestClient) -> None:
    response = secured.post("/api/chat", json=QUESTION, headers={"X-API-Key": KEY})

    assert response.status_code == 200
    assert response.json()["grounded"] is True


def test_stream_requires_key(secured: TestClient) -> None:
    response = secured.post("/api/chat/stream", json=QUESTION)

    assert response.status_code == 401


def test_search_requires_key(secured: TestClient) -> None:
    unauthenticated = secured.post("/api/search", json={"query": "booking"})
    authenticated = secured.post(
        "/api/search", json={"query": "booking"}, headers={"X-API-Key": KEY}
    )

    assert unauthenticated.status_code == 401
    assert authenticated.status_code == 200


def test_sources_requires_key(secured: TestClient) -> None:
    response = secured.get("/api/sources/corpus%2Fbooking-conflicts.md%230")

    assert response.status_code == 401


def test_health_stays_open(secured: TestClient) -> None:
    assert secured.get("/api/health").status_code == 200


def test_metrics_requires_key(secured: TestClient) -> None:
    unauthenticated = secured.get("/metrics")
    authenticated = secured.get("/metrics", headers={"X-API-Key": KEY})

    assert unauthenticated.status_code == 401
    assert authenticated.status_code == 200


def test_unset_key_leaves_api_open(secured: TestClient) -> None:
    app.dependency_overrides[get_api_key] = lambda: ""

    response = secured.post("/api/chat", json=QUESTION)

    assert response.status_code == 200
