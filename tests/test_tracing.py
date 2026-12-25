from collections.abc import AsyncIterator

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from copilot.config import Settings
from copilot.embeddings.fake import FakeEmbedder
from copilot.llm.base import LLMResult, Message
from copilot.rag.pipeline import AnswerDependencies, answer
from copilot.store.base import StoredChunk
from copilot.store.local import LocalJsonStore

TEXT = "Check overlapping reservations before changing a booking."
QUESTION = "How do I check overlapping reservations?"


class CountingLLM:
    async def complete(self, messages: list[Message]) -> LLMResult:
        return LLMResult(
            text="Check overlapping reservations first [1]",
            prompt_tokens=1000,
            completion_tokens=500,
        )

    async def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        yield "Check [1]"


async def _store(path) -> LocalJsonStore:
    vector = (await FakeEmbedder().embed([TEXT]))[0]
    store = LocalJsonStore(path)
    await store.upsert(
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
    return store


def _tracer(exporter: InMemorySpanExporter):
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider.get_tracer("test")


def _spans(exporter: InMemorySpanExporter) -> dict[str, object]:
    return {span.name: span for span in exporter.get_finished_spans()}


async def test_answer_records_retrieve_and_generate_spans(tmp_path) -> None:
    exporter = InMemorySpanExporter()
    deps = AnswerDependencies(
        FakeEmbedder(),
        await _store(tmp_path / "index.json"),
        CountingLLM(),
        min_relevance=0.1,
        tracer=_tracer(exporter),
    )

    await answer(QUESTION, deps)

    spans = _spans(exporter)
    assert set(spans) == {"retrieve", "generate"}
    assert spans["retrieve"].attributes["retrieval.top_k"] == 4
    assert spans["retrieve"].attributes["retrieval.best_score"] > 0
    assert spans["generate"].attributes["llm.prompt_tokens"] == 1000
    assert spans["generate"].attributes["llm.completion_tokens"] == 500


async def test_estimated_cost_uses_configured_prices(tmp_path) -> None:
    exporter = InMemorySpanExporter()
    deps = AnswerDependencies(
        FakeEmbedder(),
        await _store(tmp_path / "index.json"),
        CountingLLM(),
        min_relevance=0.1,
        tracer=_tracer(exporter),
        prompt_price_per_1k_usd=0.002,
        completion_price_per_1k_usd=0.004,
    )

    await answer(QUESTION, deps)

    cost = _spans(exporter)["generate"].attributes["llm.estimated_cost_usd"]
    assert cost == pytest.approx(0.004)


async def test_estimated_cost_defaults_to_zero(tmp_path) -> None:
    exporter = InMemorySpanExporter()
    deps = AnswerDependencies(
        FakeEmbedder(),
        await _store(tmp_path / "index.json"),
        CountingLLM(),
        min_relevance=0.1,
        tracer=_tracer(exporter),
    )

    await answer(QUESTION, deps)

    assert _spans(exporter)["generate"].attributes["llm.estimated_cost_usd"] == 0.0


async def test_refusal_records_retrieve_span_only(tmp_path) -> None:
    exporter = InMemorySpanExporter()
    deps = AnswerDependencies(
        FakeEmbedder(),
        await _store(tmp_path / "index.json"),
        CountingLLM(),
        min_relevance=1.0,
        tracer=_tracer(exporter),
    )

    result = await answer(QUESTION, deps)

    assert result.grounded is False
    assert set(_spans(exporter)) == {"retrieve"}


def test_settings_reads_llm_prices(monkeypatch) -> None:
    monkeypatch.setenv("LLM_PROMPT_PRICE_PER_1K_USD", "0.0025")
    monkeypatch.setenv("LLM_COMPLETION_PRICE_PER_1K_USD", "0.01")

    settings = Settings(_env_file=None)

    assert settings.llm_prompt_price_per_1k_usd == 0.0025
    assert settings.llm_completion_price_per_1k_usd == 0.01
