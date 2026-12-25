"""BM25 lexical scoring for stored chunks."""

import math
from collections import Counter
from collections.abc import Sequence

from copilot.embeddings.fake import tokenize
from copilot.store.base import StoredChunk


def bm25_scores(query: str, chunks: Sequence[StoredChunk]) -> dict[str, float]:
    count = len(chunks)
    if not count:
        return {}

    query_tokens = tokenize(query)
    document_tokens = [tokenize(chunk.text) for chunk in chunks]
    lengths = [len(tokens) for tokens in document_tokens]
    average_length = sum(lengths) / count
    document_frequency = Counter(
        token for tokens in document_tokens for token in set(tokens)
    )
    scores = {chunk.chunk_id: 0.0 for chunk in chunks}
    k1 = 1.5
    b = 0.75

    for chunk, tokens, length in zip(chunks, document_tokens, lengths, strict=True):
        term_frequency = Counter(tokens)
        score = 0.0
        for term in query_tokens:
            tf = term_frequency[term]
            if not tf:
                continue
            df = document_frequency[term]
            inverse_document_frequency = math.log(1 + (count - df + 0.5) / (df + 0.5))
            length_normalizer = 1 - b + b * length / average_length if average_length else 1
            score += (
                inverse_document_frequency
                * tf
                * (k1 + 1)
                / (tf + k1 * length_normalizer)
            )
        scores[chunk.chunk_id] = score
    return scores