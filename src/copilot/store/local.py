"""In-memory vector store with JSON persistence, for local runs and tests."""

import json
from dataclasses import asdict
from pathlib import Path

from copilot.store.base import SearchHit, StoredChunk


class LocalJsonStore:
    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)
        self._items: list[StoredChunk] = []

    async def upsert(self, items: list[StoredChunk]) -> None:
        position = {item.chunk_id: i for i, item in enumerate(self._items)}
        for item in items:
            if item.chunk_id in position:
                self._items[position[item.chunk_id]] = item
            else:
                position[item.chunk_id] = len(self._items)
                self._items.append(item)

    async def vector_search(self, vector: list[float], top_k: int) -> list[SearchHit]:
        if top_k <= 0:
            return []
        hits = []
        for chunk in self._items:
            score = _dot(vector, chunk.vector)
            hits.append(SearchHit(chunk=chunk, score=score, vector_score=score))
        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits[:top_k]

    async def all_chunks(self) -> list[StoredChunk]:
        return list(self._items)

    async def get(self, chunk_id: str) -> StoredChunk | None:
        return next((c for c in self._items if c.chunk_id == chunk_id), None)

    def save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "chunks": [asdict(c) for c in self._items]}
        self._path.write_text(json.dumps(payload), encoding="utf-8")

    def load(self) -> None:
        payload = json.loads(self._path.read_text(encoding="utf-8"))
        self._items = [StoredChunk(**c) for c in payload["chunks"]]


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))
