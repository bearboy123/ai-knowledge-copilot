"""Vector store interface and the record types it stores and returns."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class StoredChunk:
    chunk_id: str
    path: str
    title: str
    heading: str
    text: str
    vector: list[float]


@dataclass(frozen=True, slots=True)
class SearchHit:
    chunk: StoredChunk
    score: float
    vector_score: float = 0.0


class VectorStore(Protocol):
    async def upsert(self, items: list[StoredChunk]) -> None: ...

    async def vector_search(self, vector: list[float], top_k: int) -> list[SearchHit]: ...

    async def all_chunks(self) -> list[StoredChunk]: ...

    async def get(self, chunk_id: str) -> StoredChunk | None: ...


@runtime_checkable
class HybridSearchStore(Protocol):
    async def hybrid_search(
        self, query_text: str, vector: list[float], top_k: int
    ) -> list[SearchHit]: ...
