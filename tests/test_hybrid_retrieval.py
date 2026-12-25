import math

import pytest

from copilot.embeddings.fake import FakeEmbedder, tokenize
from copilot.retrieval.hybrid import retrieve
from copilot.retrieval.keyword import bm25_scores
from copilot.store.base import StoredChunk
from copilot.store.local import LocalJsonStore


def chunk(chunk_id: str, text: str, vector: list[float] | None = None) -> StoredChunk:
    return StoredChunk(
        chunk_id=chunk_id,
        path=f"{chunk_id}.md",
        title=chunk_id,
        heading="",
        text=text,
        vector=vector or [],
    )


class FixedEmbedder:
    dimensions = 2

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]


def test_bm25_exact_error_code_ranks_only_matching_chunk() -> None:
    chunks = [
        chunk("booking", "ERR_BOOKING_409 reservation conflict"),
        chunk("postgres", "Postgres connection pool exhausted"),
    ]

    scores = bm25_scores("ERR_BOOKING_409", chunks)

    assert scores["booking"] > scores["postgres"]
    assert scores["postgres"] == 0.0


def test_bm25_empty_corpus_and_query_return_empty_scores() -> None:
    assert bm25_scores("booking", []) == {}
    assert bm25_scores("!!!", [chunk("a", "booking conflict")]) == {"a": 0.0}


def test_bm25_matches_fake_embedder_tokenizer() -> None:
    tokens = tokenize("ERR_BOOKING_409: Café's token2")
    assert tokens == ["err", "booking", "café", "s", "token"]
    scores = bm25_scores("ERR_BOOKING_409", [chunk("a", "ERR_BOOKING_409")])
    assert scores["a"] > 0.0


async def test_paraphrase_retrieves_relevant_chunk_by_vector() -> None:
    embedder = FakeEmbedder()
    texts = [
        "Rotate the GitHub token before it expires.",
        "Troubleshoot a PostgreSQL connection pool timeout.",
        "Deploy a service to a local Kubernetes cluster.",
    ]
    vectors = await embedder.embed(texts)
    store = LocalJsonStore("unused.json")
    await store.upsert(
        [
            chunk("token", texts[0], vectors[0]),
            chunk("postgres", texts[1], vectors[1]),
            chunk("kind", texts[2], vectors[2]),
        ]
    )

    hits = await retrieve("How do I renew an expiring GitHub credential?", embedder, store, 4)

    assert hits
    assert hits[0].chunk.chunk_id == "token"
    assert hits[0].vector_score > 0.0


async def test_chunk_in_both_lists_is_unique_and_gets_larger_rrf() -> None:
    store = LocalJsonStore("unused.json")
    await store.upsert(
        [
            chunk("vector-only", "Unrelated vector candidate", [1.0, 0.0]),
            chunk("both", "ERR_BOOKING_409 conflict", [0.8, 0.6]),
            chunk("keyword-only", "ERR_BOOKING_409 exact keyword", [0.0, 1.0]),
        ]
    )

    hits = await retrieve("ERR_BOOKING_409", FixedEmbedder(), store, 10)
    by_id = {hit.chunk.chunk_id: hit for hit in hits}

    assert len(hits) == len(by_id)
    assert by_id["both"].score > by_id["vector-only"].score
    assert by_id["both"].score > by_id["keyword-only"].score
    assert by_id["both"].vector_score == pytest.approx(0.8)
    assert by_id["keyword-only"].vector_score == 0.0
    assert math.isclose(by_id["both"].score, 1 / 61 + 1 / 62)
