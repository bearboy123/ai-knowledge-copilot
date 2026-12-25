"""Build the search index from a Markdown folder."""

import argparse
import asyncio
from pathlib import Path

from copilot.config import Settings
from copilot.ingest.pipeline import ingest_folder
from copilot.providers import build_azure_search_store, build_embedder
from copilot.store.local import LocalJsonStore


async def _ingest(folder: Path, settings: Settings) -> int:
    if settings.vector_store == "azure":
        if settings.embeddings_provider != "azure":
            raise ValueError("VECTOR_STORE=azure requires EMBEDDINGS_PROVIDER=azure")
        store = build_azure_search_store(settings)
        await store.ensure_index(settings.embedding_dimensions)
        return await ingest_folder(folder, build_embedder(settings), store)

    if settings.embeddings_provider != "fake":
        raise ValueError("The local vector store requires EMBEDDINGS_PROVIDER=fake")
    local = LocalJsonStore(settings.local_index_path)
    count = await ingest_folder(folder, build_embedder(settings), local)
    await asyncio.to_thread(local.save)
    return count


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Index Markdown files into the configured vector store"
    )
    parser.add_argument("folder", type=Path, help="folder containing Markdown files")
    args = parser.parse_args()
    count = asyncio.run(_ingest(args.folder, Settings()))
    print(f"Ingested {count} chunks from {args.folder}")


if __name__ == "__main__":
    main()
