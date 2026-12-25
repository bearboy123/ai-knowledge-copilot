"""Azure AI Search vector store over the REST API, with hybrid (text plus vector) queries."""

import asyncio
import base64
import math
from typing import Any

import httpx

from copilot.http_retry import DEFAULT_TIMEOUT_SECONDS, Sleep, send_with_retry
from copilot.store.base import SearchHit, StoredChunk

API_VERSION = "2024-07-01"
PROFILE_NAME = "hnsw-profile"
UPLOAD_BATCH_SIZE = 100
VECTOR_CANDIDATES = 20
PAGE_SIZE = 1000
SELECT = "id,path,title,heading,text,vector"


class AzureSearchStore:
    def __init__(
        self,
        endpoint: str,
        api_key: str,
        index: str,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self._index = index
        self._base = f"{endpoint.rstrip('/')}/indexes/{index}"
        self._params = {"api-version": API_VERSION}
        self._headers = {"api-key": api_key}
        self._sleep = sleep

    async def ensure_index(self, dimensions: int) -> None:
        response = await self._request("PUT", "", _index_definition(self._index, dimensions))
        response.raise_for_status()

    async def upsert(self, items: list[StoredChunk]) -> None:
        for start in range(0, len(items), UPLOAD_BATCH_SIZE):
            batch = items[start : start + UPLOAD_BATCH_SIZE]
            documents = [_document(item) for item in batch]
            response = await self._request("POST", "/docs/index", {"value": documents})
            response.raise_for_status()
            if not all(result.get("status") for result in response.json()["value"]):
                raise RuntimeError("Azure AI Search rejected some documents")

    async def hybrid_search(
        self, query_text: str, vector: list[float], top_k: int
    ) -> list[SearchHit]:
        if top_k <= 0:
            return []
        body = {
            "search": query_text,
            "top": top_k,
            "select": SELECT,
            "vectorQueries": [_vector_query(vector, VECTOR_CANDIDATES)],
        }
        return await self._search(body, vector)

    async def vector_search(self, vector: list[float], top_k: int) -> list[SearchHit]:
        if top_k <= 0:
            return []
        body = {"top": top_k, "select": SELECT, "vectorQueries": [_vector_query(vector, top_k)]}
        return await self._search(body, vector)

    async def all_chunks(self) -> list[StoredChunk]:
        chunks: list[StoredChunk] = []
        skip = 0
        while True:
            body = {"search": "*", "top": PAGE_SIZE, "skip": skip, "select": SELECT}
            response = await self._request("POST", "/docs/search", body)
            response.raise_for_status()
            page = response.json()["value"]
            chunks.extend(_chunk(document) for document in page)
            if len(page) < PAGE_SIZE:
                return chunks
            skip += PAGE_SIZE

    async def get(self, chunk_id: str) -> StoredChunk | None:
        response = await self._request("GET", f"/docs/{_key(chunk_id)}", None)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return _chunk(response.json())

    async def _search(self, body: dict[str, Any], query_vector: list[float]) -> list[SearchHit]:
        response = await self._request("POST", "/docs/search", body)
        response.raise_for_status()
        return [
            SearchHit(
                chunk=_chunk(document),
                score=float(document["@search.score"]),
                vector_score=_cosine(query_vector, document["vector"]),
            )
            for document in response.json()["value"]
        ]

    async def _request(self, method: str, path: str, body: dict[str, Any] | None) -> httpx.Response:
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
            return await send_with_retry(
                lambda: client.request(
                    method,
                    f"{self._base}{path}",
                    params=self._params,
                    headers=self._headers,
                    json=body,
                ),
                self._sleep,
            )


def _index_definition(name: str, dimensions: int) -> dict[str, Any]:
    return {
        "name": name,
        "fields": [
            {"name": "id", "type": "Edm.String", "key": True, "filterable": True},
            {"name": "path", "type": "Edm.String", "filterable": True},
            {"name": "title", "type": "Edm.String", "searchable": True},
            {"name": "heading", "type": "Edm.String", "searchable": True},
            {"name": "text", "type": "Edm.String", "searchable": True},
            {
                "name": "vector",
                "type": "Collection(Edm.Single)",
                "searchable": True,
                "dimensions": dimensions,
                "vectorSearchProfile": PROFILE_NAME,
            },
        ],
        "vectorSearch": {
            "algorithms": [
                {
                    "name": "hnsw-algorithm",
                    "kind": "hnsw",
                    "hnswParameters": {"metric": "cosine", "m": 4, "efConstruction": 400},
                }
            ],
            "profiles": [{"name": PROFILE_NAME, "algorithm": "hnsw-algorithm"}],
        },
    }


def _key(chunk_id: str) -> str:
    # Azure keys allow only letters, digits, "_", "-" and "="; chunk ids contain "/", "." and "#".
    return base64.urlsafe_b64encode(chunk_id.encode("utf-8")).decode("ascii")


def _chunk_id(key: str) -> str:
    return base64.urlsafe_b64decode(key.encode("ascii")).decode("utf-8")


def _document(item: StoredChunk) -> dict[str, Any]:
    return {
        "@search.action": "mergeOrUpload",
        "id": _key(item.chunk_id),
        "path": item.path,
        "title": item.title,
        "heading": item.heading,
        "text": item.text,
        "vector": item.vector,
    }


def _chunk(document: dict[str, Any]) -> StoredChunk:
    return StoredChunk(
        chunk_id=_chunk_id(document["id"]),
        path=document.get("path") or "",
        title=document.get("title") or "",
        heading=document.get("heading") or "",
        text=document.get("text") or "",
        vector=[float(x) for x in document["vector"]],
    )


def _vector_query(vector: list[float], k: int) -> dict[str, Any]:
    return {"kind": "vector", "vector": vector, "fields": "vector", "k": k}


def _cosine(a: list[float], b: list[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    if norm == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True)) / norm
