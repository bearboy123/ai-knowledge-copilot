import asyncio
from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from copilot.api.app import app, get_rag_dependencies
from copilot.embeddings.fake import FakeEmbedder
from copilot.llm.base import LLMResult, Message
from copilot.llm.fake import FakeLLM
from copilot.rag.pipeline import AnswerDependencies
from copilot.store.base import StoredChunk
from copilot.store.local import LocalJsonStore


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    text = "Check overlapping reservations before changing a booking."
    embedder = FakeEmbedder()
    vector = asyncio.run(embedder.embed([text]))[0]
    store = LocalJsonStore(tmp_path / "index.json")
    asyncio.run(
        store.upsert(
            [
                StoredChunk(
                    chunk_id="corpus/booking-conflicts.md#0",
                    path="corpus/booking-conflicts.md",
                    title="Booking Conflict Resolution",
                    heading="Conflict checks",
                    text=text,
                    vector=vector,
                )
            ]
        )
    )
    dependencies = AnswerDependencies(embedder, store, FakeLLM(), min_relevance=0.1)
    previous = app.dependency_overrides.get(get_rag_dependencies)
    app.dependency_overrides[get_rag_dependencies] = lambda: dependencies
    try:
        yield TestClient(app)
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_rag_dependencies, None)
        else:
            app.dependency_overrides[get_rag_dependencies] = previous


def test_chat_uses_pipeline_and_returns_citations(client: TestClient) -> None:
    response = client.post(
        "/api/chat", json={"question": "How do I check overlapping reservations?"}
    )

    assert response.status_code == 200
    result = response.json()
    assert (
        result["answer"]
        == "Based on the documentation: Check overlapping reservations before changing a booking. [1]"
    )
    assert result["grounded"] is True
    assert result["citations"] == [
        {
            "id": "corpus/booking-conflicts.md#0",
            "title": "Booking Conflict Resolution",
            "path": "corpus/booking-conflicts.md",
        }
    ]


class UnreachableLLM:
    async def complete(self, messages: list[Message]) -> LLMResult:
        raise httpx.ConnectError("connection refused at internal-llm:443")


def test_chat_returns_503_without_leaking_upstream_error(client: TestClient) -> None:
    current = app.dependency_overrides[get_rag_dependencies]()
    app.dependency_overrides[get_rag_dependencies] = lambda: AnswerDependencies(
        current.embedder, current.store, UnreachableLLM(), min_relevance=0.1
    )

    response = client.post("/api/chat", json={"question": "How do I check reservations?"})

    assert response.status_code == 503
    assert response.json() == {"detail": "Upstream service unavailable"}
    assert "internal-llm" not in response.text


def test_chat_rejects_empty_question(client: TestClient) -> None:
    response = client.post("/api/chat", json={"question": ""})

    assert response.status_code == 422


def test_chat_rejects_whitespace_only_question(client: TestClient) -> None:
    response = client.post("/api/chat", json={"question": "   \n\t  "})

    assert response.status_code == 422


def test_chat_rejects_question_over_2000_characters(client: TestClient) -> None:
    response = client.post("/api/chat", json={"question": "x" * 2001})

    assert response.status_code == 422


def test_source_returns_cited_chunk_with_path_id(client: TestClient) -> None:
    response = client.get("/api/sources/corpus%2Fbooking-conflicts.md%230")

    assert response.status_code == 200
    assert response.json() == {
        "id": "corpus/booking-conflicts.md#0",
        "title": "Booking Conflict Resolution",
        "path": "corpus/booking-conflicts.md",
        "text": "Check overlapping reservations before changing a booking.",
    }


def test_source_returns_404_for_unknown_id(client: TestClient) -> None:
    response = client.get("/api/sources/unknown")

    assert response.status_code == 404
