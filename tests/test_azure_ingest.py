import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
import respx

from copilot.config import Settings
from copilot.ingest.__main__ import _ingest

OAI = "https://oai.example.com"
SEARCH = "https://search.example.com"
EMBED_URL = f"{OAI}/openai/deployments/embed-deploy/embeddings"
INDEX_URL = f"{SEARCH}/indexes/docs"
UPLOAD_URL = f"{SEARCH}/indexes/docs/docs/index"


def _corpus(tmp_path: Path) -> Path:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "disk-full.md").write_text(
        "# Disk full\n\n## Symptoms\n\nFree space on the volume.\n", encoding="utf-8"
    )
    return corpus


def _azure_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "vector_store": "azure",
        "embeddings_provider": "azure",
        "azure_openai_endpoint": OAI,
        "azure_openai_key": "oai-key",
        "azure_openai_embeddings_deployment": "embed-deploy",
        "azure_search_endpoint": SEARCH,
        "azure_search_key": "search-key",
        "azure_search_index": "docs",
        "embedding_dimensions": 3,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def _embed(request: httpx.Request) -> httpx.Response:
    inputs = json.loads(request.read())["input"]
    data = [{"index": i, "embedding": [1.0, 0.0, 0.0]} for i in range(len(inputs))]
    return httpx.Response(200, json={"data": data})


def _accept_all(request: httpx.Request) -> httpx.Response:
    count = len(json.loads(request.read())["value"])
    return httpx.Response(200, json={"value": [{"status": True, "statusCode": 200}] * count})


def _recorded(
    calls: list[str], name: str, handler: Callable[[httpx.Request], httpx.Response]
) -> Callable[[httpx.Request], httpx.Response]:
    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(name)
        return handler(request)

    return respond


async def test_azure_ingest_creates_index_then_uploads_embedded_chunks(tmp_path: Path) -> None:
    calls: list[str] = []
    with respx.mock(assert_all_called=True) as router:
        router.put(INDEX_URL).mock(
            side_effect=_recorded(calls, "index", lambda _: httpx.Response(201, json={}))
        )
        router.post(EMBED_URL).mock(side_effect=_recorded(calls, "embed", _embed))
        upload = router.post(UPLOAD_URL).mock(side_effect=_recorded(calls, "upload", _accept_all))

        count = await _ingest(_corpus(tmp_path), _azure_settings())

    assert count >= 1
    assert calls[0] == "index"
    assert calls.index("embed") < calls.index("upload")
    documents = [doc for call in upload.calls for doc in json.loads(call.request.read())["value"]]
    assert len(documents) == count
    assert all(len(doc["vector"]) == 3 for doc in documents)


@pytest.mark.parametrize(
    "overrides",
    [{"vector_store": "local"}, {"embeddings_provider": "fake"}],
)
async def test_mismatched_provider_pair_is_rejected(
    tmp_path: Path, overrides: dict[str, str]
) -> None:
    with pytest.raises(ValueError):
        await _ingest(_corpus(tmp_path), _azure_settings(**overrides))


async def test_local_ingest_still_writes_local_index(tmp_path: Path) -> None:
    settings = Settings(
        vector_store="local",
        embeddings_provider="fake",
        local_index_path=tmp_path / "index.json",
    )

    count = await _ingest(_corpus(tmp_path), settings)

    assert count >= 1
    assert (tmp_path / "index.json").is_file()
