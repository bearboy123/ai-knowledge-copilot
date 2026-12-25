from pathlib import Path

import pytest

from copilot.store.base import StoredChunk
from copilot.store.local import LocalJsonStore


def make(chunk_id: str, vector: list[float], text: str = "body") -> StoredChunk:
    return StoredChunk(
        chunk_id=chunk_id,
        path="runbooks/a.md",
        title="A",
        heading="Section",
        text=text,
        vector=vector,
    )


async def test_upsert_replaces_same_id(tmp_path: Path) -> None:
    store = LocalJsonStore(tmp_path / "index.json")
    await store.upsert([make("a#0", [1.0, 0.0], "old")])
    await store.upsert([make("a#0", [0.0, 1.0], "new"), make("b#0", [1.0, 0.0])])

    chunks = await store.all_chunks()

    assert [c.chunk_id for c in chunks] == ["a#0", "b#0"]
    assert chunks[0].text == "new"
    assert chunks[0].vector == [0.0, 1.0]


async def test_search_orders_by_dot_product_descending(tmp_path: Path) -> None:
    store = LocalJsonStore(tmp_path / "index.json")
    await store.upsert(
        [make("low", [0.0, 1.0]), make("high", [1.0, 0.0]), make("mid", [0.6, 0.8])]
    )

    hits = await store.vector_search([1.0, 0.0], top_k=3)

    assert [h.chunk.chunk_id for h in hits] == ["high", "mid", "low"]
    assert [h.score for h in hits] == pytest.approx([1.0, 0.6, 0.0])


async def test_search_respects_top_k(tmp_path: Path) -> None:
    store = LocalJsonStore(tmp_path / "index.json")
    await store.upsert([make("a#0", [1.0, 0.0]), make("b#0", [0.0, 1.0])])

    assert len(await store.vector_search([1.0, 0.0], top_k=1)) == 1
    assert await store.vector_search([1.0, 0.0], top_k=0) == []


async def test_search_on_empty_store_returns_nothing(tmp_path: Path) -> None:
    store = LocalJsonStore(tmp_path / "index.json")
    assert await store.vector_search([1.0, 0.0], top_k=4) == []


async def test_save_and_load_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "data" / "index.json"
    store = LocalJsonStore(path)
    await store.upsert([make("a#0", [0.6, 0.8], "café and naïve text")])
    store.save()

    loaded = LocalJsonStore(path)
    loaded.load()

    assert await loaded.all_chunks() == await store.all_chunks()


async def test_get_returns_chunk_or_none(tmp_path: Path) -> None:
    store = LocalJsonStore(tmp_path / "index.json")
    await store.upsert([make("a#0", [1.0, 0.0])])

    found = await store.get("a#0")

    assert found is not None
    assert found.chunk_id == "a#0"
    assert await store.get("missing#9") is None
