import math

import pytest

from copilot.embeddings.base import Embedder
from copilot.embeddings.fake import FakeEmbedder


def dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


async def test_same_text_gives_same_vector() -> None:
    embedder = FakeEmbedder()
    first, second = await embedder.embed(["Booking conflict 409", "Booking conflict 409"])
    assert first == second


@pytest.mark.parametrize("dimensions", [1, 16, 256])
async def test_vector_length_matches_dimensions(dimensions: int) -> None:
    embedder = FakeEmbedder(dimensions=dimensions)
    vectors = await embedder.embed(["one two three", "another text"])
    assert embedder.dimensions == dimensions
    assert all(len(v) == dimensions for v in vectors)


async def test_vectors_are_unit_length() -> None:
    vectors = await FakeEmbedder().embed(["rotate the github token", "postgres pool exhausted"])
    for vector in vectors:
        assert math.isclose(math.sqrt(dot(vector, vector)), 1.0)


async def test_empty_text_gives_zero_vector() -> None:
    [vector] = await FakeEmbedder(dimensions=32).embed(["  !!! 123 "])
    assert vector == [0.0] * 32


async def test_empty_batch_returns_empty_list() -> None:
    assert await FakeEmbedder().embed([]) == []


async def test_tokeniser_is_case_and_punctuation_insensitive() -> None:
    embedder = FakeEmbedder()
    upper, plain = await embedder.embed(["ROLLBACK, the deploy!", "rollback the deploy"])
    assert upper == plain


async def test_shared_words_score_higher_than_unrelated_text() -> None:
    embedder = FakeEmbedder()
    query, related, unrelated = await embedder.embed(
        [
            "how do I rotate a github token",
            "rotate the github token when it expires",
            "banana smoothie with frozen yogurt",
        ]
    )
    assert dot(query, related) > dot(query, unrelated)


def test_fake_embedder_satisfies_protocol_shape() -> None:
    embedder: Embedder = FakeEmbedder()
    assert isinstance(embedder.dimensions, int)


def test_non_positive_dimensions_rejected() -> None:
    with pytest.raises(ValueError):
        FakeEmbedder(dimensions=0)
