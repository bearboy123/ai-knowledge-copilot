import base64
import json

import httpx
import pytest
import respx

from copilot.embeddings.fake import FakeEmbedder
from copilot.retrieval.hybrid import retrieve
from copilot.store.azure_search import AzureSearchStore
from copilot.store.base import SearchHit, StoredChunk

ENDPOINT = "https://search.example.com"
BASE = f"{ENDPOINT}/indexes/docs"
CHUNK_ID = "runbooks/disk-full.md#0"
KEY = base64.urlsafe_b64encode(CHUNK_ID.encode()).decode()


class RecordingSleep:
    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        self.delays.append(delay)


def _store(sleep: RecordingSleep | None = None) -> AzureSearchStore:
    return AzureSearchStore(ENDPOINT, "test-key", "docs", sleep=sleep or RecordingSleep())


def _chunk(chunk_id: str = CHUNK_ID, vector: list[float] | None = None) -> StoredChunk:
    return StoredChunk(
        chunk_id=chunk_id,
        path="runbooks/disk-full.md",
        title="Disk full",
        heading="Symptoms",
        text="Free space on the volume.",
        vector=vector or [1.0, 0.0, 0.0],
    )


def _document(
    chunk_id: str = CHUNK_ID, vector: list[float] | None = None, score: float = 0.5
) -> dict:
    return {
        "@search.score": score,
        "id": base64.urlsafe_b64encode(chunk_id.encode()).decode(),
        "path": "runbooks/disk-full.md",
        "title": "Disk full",
        "heading": "Symptoms",
        "text": "Free space on the volume.",
        "vector": vector or [0.6, 0.8, 0.0],
    }


def _accept_all(request: httpx.Request) -> httpx.Response:
    count = len(json.loads(request.read())["value"])
    return httpx.Response(200, json={"value": [{"status": True, "statusCode": 200}] * count})


async def test_ensure_index_puts_schema_with_hnsw_vector_field() -> None:
    with respx.mock(assert_all_called=True) as router:
        route = router.put(BASE).mock(return_value=httpx.Response(201, json={"name": "docs"}))
        await _store().ensure_index(dimensions=3)

    request = route.calls.last.request
    assert request.headers["api-key"] == "test-key"
    assert request.url.params["api-version"] == "2024-07-01"
    body = json.loads(request.read())
    fields = {field["name"]: field for field in body["fields"]}
    assert set(fields) == {"id", "path", "title", "heading", "text", "vector"}
    assert fields["id"]["key"] is True
    for name in ("title", "heading", "text"):
        assert fields[name]["type"] == "Edm.String"
        assert fields[name]["searchable"] is True
    assert fields["vector"]["type"] == "Collection(Edm.Single)"
    assert fields["vector"]["dimensions"] == 3
    profiles = {p["name"]: p for p in body["vectorSearch"]["profiles"]}
    algorithms = {a["name"]: a for a in body["vectorSearch"]["algorithms"]}
    profile = profiles[fields["vector"]["vectorSearchProfile"]]
    assert algorithms[profile["algorithm"]]["kind"] == "hnsw"


async def test_upsert_merges_document_with_encoded_key() -> None:
    with respx.mock(assert_all_called=True) as router:
        route = router.post(f"{BASE}/docs/index").mock(side_effect=_accept_all)
        await _store().upsert([_chunk(vector=[0.1, 0.2, 0.3])])

    request = route.calls.last.request
    assert request.headers["api-key"] == "test-key"
    document = json.loads(request.read())["value"][0]
    assert document["@search.action"] == "mergeOrUpload"
    assert document["id"] == KEY
    assert document["path"] == "runbooks/disk-full.md"
    assert document["title"] == "Disk full"
    assert document["heading"] == "Symptoms"
    assert document["text"] == "Free space on the volume."
    assert document["vector"] == pytest.approx([0.1, 0.2, 0.3])


async def test_upsert_sends_batches_of_100() -> None:
    chunks = [_chunk(chunk_id=f"doc.md#{i}") for i in range(150)]
    with respx.mock(assert_all_called=True) as router:
        route = router.post(f"{BASE}/docs/index").mock(side_effect=_accept_all)
        await _store().upsert(chunks)

    sizes = [len(json.loads(call.request.read())["value"]) for call in route.calls]
    assert sizes == [100, 50]


async def test_upsert_raises_when_a_document_is_rejected() -> None:
    def reject(request: httpx.Request) -> httpx.Response:
        return httpx.Response(207, json={"value": [{"status": False, "statusCode": 400}]})

    with respx.mock(assert_all_called=True) as router:
        router.post(f"{BASE}/docs/index").mock(side_effect=reject)
        with pytest.raises(RuntimeError):
            await _store().upsert([_chunk()])


async def test_hybrid_search_sends_text_and_vector_in_one_request() -> None:
    response = {"value": [_document(vector=[0.6, 0.8, 0.0], score=0.0328)]}
    with respx.mock(assert_all_called=True) as router:
        route = router.post(f"{BASE}/docs/search").mock(
            return_value=httpx.Response(200, json=response)
        )
        hits = await _store().hybrid_search("disk full", [1.0, 0.0, 0.0], top_k=4)

    body = json.loads(route.calls.last.request.read())
    assert body["search"] == "disk full"
    assert body["top"] == 4
    assert body["vectorQueries"] == [
        {"kind": "vector", "vector": [1.0, 0.0, 0.0], "fields": "vector", "k": 20}
    ]
    assert "vector" in body["select"].split(",")
    assert len(hits) == 1
    assert hits[0].chunk.chunk_id == CHUNK_ID
    assert hits[0].score == pytest.approx(0.0328)
    assert hits[0].vector_score == pytest.approx(0.6)


async def test_vector_search_sends_vector_query_without_text() -> None:
    with respx.mock(assert_all_called=True) as router:
        route = router.post(f"{BASE}/docs/search").mock(
            return_value=httpx.Response(200, json={"value": [_document(score=0.9)]})
        )
        hits = await _store().vector_search([1.0, 0.0, 0.0], top_k=2)

    body = json.loads(route.calls.last.request.read())
    assert "search" not in body
    assert body["vectorQueries"][0]["k"] == 2
    assert body["top"] == 2
    assert hits[0].chunk.chunk_id == CHUNK_ID


async def test_get_returns_chunk_or_none() -> None:
    with respx.mock(assert_all_called=True) as router:
        router.get(f"{BASE}/docs/{KEY}").mock(
            return_value=httpx.Response(200, json=_document(vector=[1.0, 0.0, 0.0]))
        )
        found = await _store().get(CHUNK_ID)
        missing_key = base64.urlsafe_b64encode(b"missing").decode()
        router.get(f"{BASE}/docs/{missing_key}").mock(return_value=httpx.Response(404))
        missing = await _store().get("missing")

    assert found is not None
    assert found.chunk_id == CHUNK_ID
    assert found.vector == [1.0, 0.0, 0.0]
    assert missing is None


async def test_all_chunks_pages_until_a_short_page() -> None:
    def page(request: httpx.Request) -> httpx.Response:
        skip = json.loads(request.read())["skip"]
        size = 1000 if skip == 0 else 2
        docs = [_document(chunk_id=f"d.md#{skip + i}") for i in range(size)]
        return httpx.Response(200, json={"value": docs})

    with respx.mock(assert_all_called=True) as router:
        route = router.post(f"{BASE}/docs/search").mock(side_effect=page)
        chunks = await _store().all_chunks()

    assert len(chunks) == 1002
    assert [json.loads(c.request.read())["skip"] for c in route.calls] == [0, 1000]


async def test_ensure_index_retries_throttling_then_succeeds() -> None:
    sleep = RecordingSleep()
    responses = [httpx.Response(503), httpx.Response(201, json={"name": "docs"})]
    with respx.mock(assert_all_called=True) as router:
        router.put(BASE).mock(side_effect=responses)
        await _store(sleep).ensure_index(dimensions=3)

    assert sleep.delays == [1.0]


async def test_retrieve_uses_hybrid_search_when_store_supports_it() -> None:
    expected = [SearchHit(chunk=_chunk(), score=0.03, vector_score=0.6)]

    class RecordingHybridStore:
        def __init__(self) -> None:
            self.calls: list[tuple[str, list[float], int]] = []

        async def hybrid_search(
            self, query_text: str, vector: list[float], top_k: int
        ) -> list[SearchHit]:
            self.calls.append((query_text, vector, top_k))
            return expected

    store = RecordingHybridStore()
    embedder = FakeEmbedder(dimensions=4)
    hits = await retrieve("disk full", embedder, store, top_k=2)  # type: ignore[arg-type]

    [(query_text, vector, top_k)] = store.calls
    assert query_text == "disk full"
    assert vector == pytest.approx((await embedder.embed(["disk full"]))[0])
    assert top_k == 2
    assert hits == expected
