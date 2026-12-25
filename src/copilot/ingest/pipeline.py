"""Read, chunk, embed and index Markdown files."""

import asyncio
from pathlib import Path

from copilot.embeddings.base import Embedder
from copilot.ingest.chunker import chunk_markdown
from copilot.store.base import StoredChunk, VectorStore


async def ingest_folder(folder: Path | str, embedder: Embedder, store: VectorStore) -> int:
    root = Path(folder)
    if not root.is_dir():
        raise FileNotFoundError(f"Markdown folder not found: {root}")

    chunks = []
    for path in sorted(root.rglob("*.md")):
        content = await asyncio.to_thread(path.read_text, encoding="utf-8")
        relative_path = path.relative_to(root).as_posix()
        chunks.extend(chunk_markdown(relative_path, content))

    for start in range(0, len(chunks), 16):
        batch = chunks[start : start + 16]
        vectors = await embedder.embed([chunk.text for chunk in batch])
        if len(vectors) != len(batch):
            raise ValueError("embedder returned a different number of vectors than input texts")
        await store.upsert(
            [
                StoredChunk(
                    chunk_id=chunk.id,
                    path=chunk.path,
                    title=chunk.title,
                    heading=chunk.heading,
                    text=chunk.text,
                    vector=vector,
                )
                for chunk, vector in zip(batch, vectors, strict=True)
            ]
        )
    return len(chunks)