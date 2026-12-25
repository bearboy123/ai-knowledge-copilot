import json
import secrets
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field, field_validator

from copilot.api.static import mount_web
from copilot.config import Settings
from copilot.embeddings.base import Embedder
from copilot.embeddings.fake import FakeEmbedder
from copilot.providers import build_azure_search_store, build_embedder, build_llm
from copilot.rag.pipeline import AnswerDependencies, answer, stream_answer
from copilot.retrieval.hybrid import retrieve
from copilot.safety import ContentChecker, build_content_checker
from copilot.store.base import HybridSearchStore, VectorStore
from copilot.store.local import LocalJsonStore
from copilot.telemetry.metrics import RequestCounterMiddleware

app = FastAPI(title="AI Knowledge Copilot")
app.add_middleware(RequestCounterMiddleware)

BLOCKED_QUESTION_DETAIL = "Question could not be processed."


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def _strip_and_reject_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("question must not be blank")
        return stripped


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=4, ge=1, le=20)


SEARCH_PROVIDERS_UNAVAILABLE = "Configured search providers are unavailable"


def _build_search_components(settings: Settings) -> tuple[Embedder, VectorStore]:
    # Each store must be paired with the embedder that produced its vectors.
    if settings.vector_store == "azure":
        if settings.embeddings_provider != "azure":
            raise HTTPException(status_code=503, detail=SEARCH_PROVIDERS_UNAVAILABLE)
        return build_embedder(settings), build_azure_search_store(settings)
    if settings.embeddings_provider != "fake":
        raise HTTPException(status_code=503, detail=SEARCH_PROVIDERS_UNAVAILABLE)
    store = LocalJsonStore(settings.local_index_path)
    if settings.local_index_path.is_file():
        store.load()
    return FakeEmbedder(), store


@lru_cache(maxsize=1)
def _default_search_components() -> tuple[Embedder, VectorStore]:
    return _build_search_components(Settings())


def get_search_components() -> tuple[Embedder, VectorStore]:
    return _default_search_components()


@lru_cache(maxsize=1)
def _default_rag_dependencies() -> AnswerDependencies:
    settings = Settings()
    embedder, store = _build_search_components(settings)
    if settings.vector_store == "local" and not settings.local_index_path.is_file():
        raise HTTPException(
            status_code=503,
            detail="Search index is missing; run ingestion and restart the server",
        )
    return AnswerDependencies(
        embedder=embedder,
        store=store,
        llm=build_llm(settings),
        top_k=settings.top_k,
        min_relevance=settings.min_relevance,
        prompt_price_per_1k_usd=settings.llm_prompt_price_per_1k_usd,
        completion_price_per_1k_usd=settings.llm_completion_price_per_1k_usd,
    )


def get_rag_dependencies() -> AnswerDependencies:
    return _default_rag_dependencies()


@lru_cache(maxsize=1)
def _default_content_checker() -> ContentChecker:
    return build_content_checker(Settings())


def get_content_checker() -> ContentChecker:
    return _default_content_checker()


async def _ensure_allowed(question: str, checker: ContentChecker) -> None:
    if not await checker.check(question):
        raise HTTPException(status_code=400, detail=BLOCKED_QUESTION_DETAIL)


@lru_cache(maxsize=1)
def _default_api_key() -> str:
    return Settings().api_key.get_secret_value()


def get_api_key() -> str:
    return _default_api_key()


def require_api_key(
    expected: Annotated[str, Depends(get_api_key)],
    x_api_key: Annotated[str | None, Header()] = None,
) -> None:
    if not expected:
        return
    if x_api_key is None or not secrets.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


@app.exception_handler(httpx.HTTPError)
async def upstream_unavailable(request: Request, exc: httpx.HTTPError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Upstream service unavailable"})


@app.get("/api/health")
def health() -> dict[str, str]:
    settings = Settings()
    if settings.vector_store == "azure":
        return {"status": "ok", "index": "remote"}
    index = "ok" if settings.local_index_path.is_file() else "missing"
    return {"status": "ok", "index": index}


@app.get("/metrics", dependencies=[Depends(require_api_key)])
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/api/chat", dependencies=[Depends(require_api_key)])
async def chat(
    request: ChatRequest,
    deps: Annotated[AnswerDependencies, Depends(get_rag_dependencies)],
    checker: Annotated[ContentChecker, Depends(get_content_checker)],
) -> dict[str, object]:
    await _ensure_allowed(request.question, checker)
    result = await answer(request.question, deps)
    return {
        "answer": result.answer,
        "citations": result.citations,
        "grounded": result.grounded,
    }


@app.post("/api/chat/stream", dependencies=[Depends(require_api_key)])
async def chat_stream(
    request: ChatRequest,
    deps: Annotated[AnswerDependencies, Depends(get_rag_dependencies)],
    checker: Annotated[ContentChecker, Depends(get_content_checker)],
) -> StreamingResponse:
    await _ensure_allowed(request.question, checker)
    return StreamingResponse(
        _sse_events(request.question, deps),
        media_type="text/event-stream",
    )


async def _sse_events(question: str, deps: AnswerDependencies) -> AsyncIterator[str]:
    try:
        async for name, data in stream_answer(question, deps):
            yield _sse(name, data)
    except httpx.HTTPError:
        # Status is already 200 once streaming starts, so the error is an event instead.
        yield _sse("error", {"detail": "Upstream service unavailable"})
        return
    yield _sse("done", {})


def _sse(name: str, data: dict[str, object]) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


@app.get("/api/sources/{source_id:path}", dependencies=[Depends(require_api_key)])
async def get_source(
    source_id: str,
    deps: Annotated[AnswerDependencies, Depends(get_rag_dependencies)],
) -> dict[str, str]:
    chunk = await deps.store.get(source_id)
    if chunk is None:
        raise HTTPException(status_code=404, detail="Source not found")
    return {
        "id": chunk.chunk_id,
        "title": chunk.title,
        "path": chunk.path,
        "text": chunk.text,
    }


@app.post("/api/search", dependencies=[Depends(require_api_key)])
async def search(
    request: SearchRequest,
    components: tuple[Embedder, VectorStore] = Depends(get_search_components),
) -> list[dict[str, str | float]]:
    embedder, store = components
    # Remote hybrid indexes are not scanned; an empty index simply returns no hits.
    if not isinstance(store, HybridSearchStore) and not await store.all_chunks():
        raise HTTPException(status_code=503, detail="Search index is empty")
    hits = await retrieve(request.query, embedder, store, request.top_k)
    return [
        {
            "id": hit.chunk.chunk_id,
            "title": hit.chunk.title,
            "path": hit.chunk.path,
            "heading": hit.chunk.heading,
            "text": hit.chunk.text,
            "score": hit.score,
        }
        for hit in hits
    ]


mount_web(app, Settings().web_dist)
