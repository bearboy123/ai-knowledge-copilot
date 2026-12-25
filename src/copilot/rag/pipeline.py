"""Retrieve context and return only answers supported by valid citations."""

from collections.abc import AsyncIterator
from dataclasses import dataclass

from opentelemetry.trace import Tracer

from copilot.embeddings.base import Embedder
from copilot.llm.base import LLM
from copilot.rag.citations import parse_citations
from copilot.rag.prompt import build_messages
from copilot.retrieval.hybrid import retrieve
from copilot.store.base import SearchHit, VectorStore
from copilot.telemetry.tracing import estimated_cost_usd, get_tracer

MIN_RELEVANCE = 0.2
REFUSAL_TEXT = "I don't know."
StreamEvent = tuple[str, dict[str, object]]


@dataclass(frozen=True, slots=True)
class Answer:
    answer: str
    citations: list[dict[str, str]]
    grounded: bool
    usage: dict[str, int]


@dataclass(frozen=True, slots=True)
class AnswerDependencies:
    embedder: Embedder
    store: VectorStore
    llm: LLM
    top_k: int = 4
    min_relevance: float = MIN_RELEVANCE
    prompt_price_per_1k_usd: float = 0.0
    completion_price_per_1k_usd: float = 0.0
    tracer: Tracer | None = None


async def answer(question: str, deps: AnswerDependencies) -> Answer:
    hits = await _retrieve_traced(question, deps)
    if not _is_relevant(hits, deps):
        return _refusal()

    with _tracer(deps).start_as_current_span("generate") as span:
        result = await deps.llm.complete(build_messages(question, hits))
        span.set_attribute("llm.prompt_tokens", result.prompt_tokens)
        span.set_attribute("llm.completion_tokens", result.completion_tokens)
        span.set_attribute(
            "llm.estimated_cost_usd",
            estimated_cost_usd(
                result.prompt_tokens,
                result.completion_tokens,
                deps.prompt_price_per_1k_usd,
                deps.completion_price_per_1k_usd,
            ),
        )

    clean_text, valid_ids = parse_citations(result.text, len(hits))
    if not valid_ids:
        return _refusal(result.prompt_tokens, result.completion_tokens)

    return Answer(
        answer=clean_text,
        citations=_citations(hits, valid_ids),
        grounded=True,
        usage={
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
        },
    )


def _tracer(deps: AnswerDependencies) -> Tracer:
    return deps.tracer if deps.tracer is not None else get_tracer()


async def _retrieve_traced(question: str, deps: AnswerDependencies) -> list[SearchHit]:
    with _tracer(deps).start_as_current_span("retrieve") as span:
        hits = await retrieve(question, deps.embedder, deps.store, deps.top_k)
        span.set_attribute("retrieval.top_k", deps.top_k)
        span.set_attribute("retrieval.best_score", max((h.vector_score for h in hits), default=0.0))
    return hits


def _is_relevant(hits: list[SearchHit], deps: AnswerDependencies) -> bool:
    return bool(hits) and max(hit.vector_score for hit in hits) >= deps.min_relevance


def _citations(hits: list[SearchHit], valid_ids: list[int]) -> list[dict[str, str]]:
    return [
        {
            "id": hits[citation_id - 1].chunk.chunk_id,
            "title": hits[citation_id - 1].chunk.title,
            "path": hits[citation_id - 1].chunk.path,
        }
        for citation_id in valid_ids
    ]


async def stream_answer(question: str, deps: AnswerDependencies) -> AsyncIterator[StreamEvent]:
    hits = await _retrieve_traced(question, deps)
    if not _is_relevant(hits, deps):
        yield "token", {"text": REFUSAL_TEXT}
        yield "citations", {"citations": [], "grounded": False}
        return

    # Buffer the whole answer: uncited model text must never reach the client.
    tokens: list[str] = []
    async for token in deps.llm.stream(build_messages(question, hits)):
        tokens.append(token)

    clean_text, valid_ids = parse_citations("".join(tokens), len(hits))
    grounded = bool(valid_ids)
    text = clean_text if grounded else REFUSAL_TEXT
    citations = _citations(hits, valid_ids) if grounded else []
    yield "token", {"text": text}
    yield "citations", {"citations": citations, "grounded": grounded}


def _refusal(prompt_tokens: int = 0, completion_tokens: int = 0) -> Answer:
    return Answer(
        answer=REFUSAL_TEXT,
        citations=[],
        grounded=False,
        usage={"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens},
    )
