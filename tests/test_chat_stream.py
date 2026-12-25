import asyncio
import json
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from copilot.api.app import app, get_rag_dependencies
from copilot.embeddings.fake import FakeEmbedder
from copilot.llm.base import LLM, LLMResult, Message
from copilot.llm.fake import FakeLLM
from copilot.rag.pipeline import AnswerDependencies
from copilot.store.base import StoredChunk
from copilot.store.local import LocalJsonStore

TEXT = "Check overlapping reservations before changing a booking."


class UncitedLLM:
    async def complete(self, messages: list[Message]) -> LLMResult:
        return LLMResult(text="Unsupported claim.", prompt_tokens=0, completion_tokens=0)

    async def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        yield "Unsupported "
        yield "claim."


class FailingLLM:
    async def complete(self, messages: list[Message]) -> LLMResult:
        raise httpx.ConnectError("upstream.example refused")

    async def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        raise httpx.ConnectError("upstream.example refused")
        yield ""


class OutOfRangeLLM:
    async def complete(self, messages: list[Message]) -> LLMResult:
        return LLMResult(text=TEXT, prompt_tokens=0, completion_tokens=0)

    async def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        yield "Check overlapping reservations [1]"
        yield " [7]"


def _deps(tmp_path: Path, llm: LLM, min_relevance: float = 0.1) -> AnswerDependencies:
    embedder = FakeEmbedder()
    vector = asyncio.run(embedder.embed([TEXT]))[0]
    store = LocalJsonStore(tmp_path / "index.json")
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
    return AnswerDependencies(
        embedder=embedder,
        store=store,
        llm=llm,
        min_relevance=min_relevance,
    )


@pytest.fixture
def use_deps() -> Iterator[Callable[[AnswerDependencies], TestClient]]:
    def install(deps: AnswerDependencies) -> TestClient:
        app.dependency_overrides[get_rag_dependencies] = lambda: deps
        return TestClient(app)

    yield install
    app.dependency_overrides.pop(get_rag_dependencies, None)


def _events(body: str) -> list[tuple[str, dict[str, object]]]:
    events: list[tuple[str, dict[str, object]]] = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


def test_stream_emits_tokens_then_citations_then_done(
    tmp_path: Path, use_deps: Callable[[AnswerDependencies], TestClient]
) -> None:
    client = use_deps(_deps(tmp_path, FakeLLM()))

    response = client.post(
        "/api/chat/stream", json={"question": "How do I check overlapping reservations?"}
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _events(response.text)
    names = [name for name, _ in events]
    assert names[-2:] == ["citations", "done"]
    assert len(names) > 2
    assert set(names[:-2]) == {"token"}
    streamed = "".join(str(data["text"]) for name, data in events if name == "token")
    assert streamed == f"Based on the documentation: {TEXT} [1]"
    assert events[-2][1] == {
        "citations": [
            {
                "id": "corpus/booking-conflicts.md#0",
                "title": "Booking Conflict Resolution",
                "path": "corpus/booking-conflicts.md",
            }
        ],
        "grounded": True,
    }


def test_stream_refusal_streams_i_dont_know_then_ungrounded(
    tmp_path: Path, use_deps: Callable[[AnswerDependencies], TestClient]
) -> None:
    client = use_deps(_deps(tmp_path, FakeLLM(), min_relevance=1.5))

    response = client.post("/api/chat/stream", json={"question": "Unrelated question"})

    events = _events(response.text)
    assert [name for name, _ in events] == ["token", "citations", "done"]
    assert events[0] == ("token", {"text": "I don't know."})
    assert events[1] == ("citations", {"citations": [], "grounded": False})


def test_stream_without_valid_citation_is_ungrounded(
    tmp_path: Path, use_deps: Callable[[AnswerDependencies], TestClient]
) -> None:
    client = use_deps(_deps(tmp_path, UncitedLLM()))

    response = client.post("/api/chat/stream", json={"question": "How do I check?"})

    events = _events(response.text)
    assert [name for name, _ in events] == ["token", "citations", "done"]
    assert events[0] == ("token", {"text": "I don't know."})
    assert "Unsupported" not in response.text
    assert events[1] == ("citations", {"citations": [], "grounded": False})


def test_stream_upstream_failure_sends_error_event(
    tmp_path: Path, use_deps: Callable[[AnswerDependencies], TestClient]
) -> None:
    client = use_deps(_deps(tmp_path, FailingLLM()))

    response = client.post("/api/chat/stream", json={"question": "How do I check?"})

    assert _events(response.text) == [
        ("error", {"detail": "Upstream service unavailable"}),
    ]
    assert "upstream.example" not in response.text


def test_stream_removes_out_of_range_citation_markers(
    tmp_path: Path, use_deps: Callable[[AnswerDependencies], TestClient]
) -> None:
    client = use_deps(_deps(tmp_path, OutOfRangeLLM()))

    response = client.post("/api/chat/stream", json={"question": "How do I check?"})

    events = _events(response.text)
    assert [name for name, _ in events] == ["token", "citations", "done"]
    assert events[0] == ("token", {"text": "Check overlapping reservations [1]"})
    assert "[7]" not in response.text
    assert events[1][1]["grounded"] is True


def test_stream_rejects_empty_question(
    tmp_path: Path, use_deps: Callable[[AnswerDependencies], TestClient]
) -> None:
    client = use_deps(_deps(tmp_path, FakeLLM()))

    response = client.post("/api/chat/stream", json={"question": ""})

    assert response.status_code == 422
