"""Merge vector and BM25 results with reciprocal rank fusion."""

from copilot.embeddings.base import Embedder
from copilot.retrieval.keyword import bm25_scores
from copilot.store.base import HybridSearchStore, SearchHit, VectorStore


async def retrieve(
    query: str, embedder: Embedder, store: VectorStore, top_k: int
) -> list[SearchHit]:
    if top_k <= 0:
        return []

    vectors = await embedder.embed([query])
    if len(vectors) != 1:
        raise ValueError("embedder must return exactly one vector for the query")

    if isinstance(store, HybridSearchStore):
        return await store.hybrid_search(query, vectors[0], top_k)

    vector_hits = await store.vector_search(vectors[0], 20)
    chunks = await store.all_chunks()
    lexical_scores = bm25_scores(query, chunks)
    keyword_chunks = sorted(
        (chunk for chunk in chunks if lexical_scores[chunk.chunk_id] > 0),
        key=lambda chunk: lexical_scores[chunk.chunk_id],
        reverse=True,
    )[:20]

    fused: dict[str, SearchHit] = {}
    for rank, hit in enumerate(vector_hits, start=1):
        vector_score = hit.vector_score if hit.vector_score != 0 else hit.score
        fused[hit.chunk.chunk_id] = SearchHit(
            chunk=hit.chunk,
            score=1 / (60 + rank),
            vector_score=vector_score,
        )

    for rank, chunk in enumerate(keyword_chunks, start=1):
        previous = fused.get(chunk.chunk_id)
        fused[chunk.chunk_id] = SearchHit(
            chunk=chunk,
            score=(previous.score if previous else 0.0) + 1 / (60 + rank),
            vector_score=previous.vector_score if previous else 0.0,
        )

    return sorted(fused.values(), key=lambda hit: hit.score, reverse=True)[:top_k]
