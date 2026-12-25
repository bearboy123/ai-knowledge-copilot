import base64
import json
from collections.abc import Iterator

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from respx.models import Route

from copilot.api.app import (
    _default_rag_dependencies,
    _default_search_components,
    app,
    get_rag_dependencies,
    get_search_components,
)
from copilot.embeddings.azure_openai import AzureOpenAIEmbedder
from copilot.llm.azure_openai import AzureOpenAILLM
from copilot.store.azure_search import AzureSearchStore

OAI = "https://oai.example.com"
SEARCH = "https://search.example.com"
EMBED_URL = f"{OAI}/openai/deployments/embed-deploy/embeddings"
CHAT_URL = f"{OAI}/openai/deployments/chat-deploy/chat/completions"
SEARCH_URL = f"{SEARCH}/indexes/docs/docs/search"
CHUNK_ID = "runbooks/disk-full.md#0"
QUESTION = "Why is the disk full?"


@pytest.fixture
def azure_env(monkeypatch, tmp_path) -> Iterator[None]:
    values = {
        "VECTOR_STORE": "azure",
        "EMBEDDINGS_PROVIDER": "azure",
        "LLM_PROVIDER": "azure",
        "AZURE_OPENAI_ENDPOINT": OAI,
        "AZURE_OPENAI_KEY": "oai-key",
        "AZURE_OPENAI_CHAT_DEPLOYMENT": "chat-deploy",
        "AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT": "embed-deploy",
        "AZURE_SEARCH_ENDPOINT": SEARCH,
        "AZURE_SEARCH_KEY": "search-key",
        "AZURE_SEARCH_INDEX": "docs",
        "EMBEDDING_DIMENSIONS": "3",
        "LOCAL_INDEX_PATH": str(tmp_path / "missing.json"),
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    _default_rag_dependencies.cache_clear()
    _default_search_components.cache_clear()
    previous = {
        dependency: app.dependency_overrides.pop(dependency, None)
        for dependency in (get_rag_dependencies, get_search_components)
    }
    try:
        yield
    finally:
        _default_rag_dependencies.cache_clear()
        _default_search_components.cache_clear()
        for dependency, override in previous.items():
            if override is not None:
                app.dependency_overrides[dependency] = override


def _document() -> dict[str, object]:
    return {
        "@search.score": 0.9,
        "id": base64.urlsafe_b64encode(CHUNK_ID.encode()).decode(),
        "path": "runbooks/disk-full.md",
        "title": "Disk full",
        "heading": "Symptoms",
        "text": "Free space on the volume.",
        "vector": [1.0, 0.0, 0.0],
    }


def _mock_azure(router: respx.Router) -> Route:
    embedding = {"data": [{"index": 0, "embedding": [1.0, 0.0, 0.0]}]}
    router.post(EMBED_URL).mock(return_value=httpx.Response(200, json=embedding))
    return router.post(SEARCH_URL).mock(
        return_value=httpx.Response(200, json={"value": [_document()]})
    )


def test_rag_dependencies_use_azure_adapters(azure_env: None) -> None:
    deps = _default_rag_dependencies()

    assert isinstance(deps.embedder, AzureOpenAIEmbedder)
    assert isinstance(deps.store, AzureSearchStore)
    assert isinstance(deps.llm, AzureOpenAILLM)


def test_chat_answers_from_azure_with_citation(azure_env: None) -> None:
    completion = {
        "choices": [{"message": {"content": "Free up space on the volume [1]."}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 8},
    }
    with respx.mock(assert_all_called=True) as router:
        _mock_azure(router)
        router.post(CHAT_URL).mock(return_value=httpx.Response(200, json=completion))

        response = TestClient(app).post("/api/chat", json={"question": QUESTION})

    assert response.status_code == 200
    body = response.json()
    assert body["grounded"] is True
    assert body["citations"] == [
        {"id": CHUNK_ID, "title": "Disk full", "path": "runbooks/disk-full.md"}
    ]


def test_search_runs_one_hybrid_query_without_scanning(azure_env: None) -> None:
    with respx.mock(assert_all_called=True) as router:
        search_route = _mock_azure(router)

        response = TestClient(app).post("/api/search", json={"query": "disk"})

    assert response.status_code == 200
    assert response.json()[0]["id"] == CHUNK_ID
    assert search_route.call_count == 1
    assert "vectorQueries" in json.loads(search_route.calls.last.request.read())


def test_health_reports_remote_index_for_azure(azure_env: None) -> None:
    response = TestClient(app).get("/api/health")

    assert response.json() == {"status": "ok", "index": "remote"}


@pytest.mark.parametrize(
    ("name", "value"),
    [("VECTOR_STORE", "local"), ("EMBEDDINGS_PROVIDER", "fake")],
)
def test_mismatched_provider_pair_is_unavailable(
    azure_env: None, monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)
    _default_search_components.cache_clear()

    response = TestClient(app).post("/api/search", json={"query": "disk"})

    assert response.status_code == 503
