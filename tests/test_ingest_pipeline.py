from pathlib import Path

import pytest

from copilot.embeddings.fake import FakeEmbedder
from copilot.ingest.pipeline import ingest_folder
from copilot.store.local import LocalJsonStore


async def test_ingest_folder_chunks_embeds_and_upserts_two_files(tmp_path: Path) -> None:
    corpus = tmp_path / "corpus"
    nested = corpus / "nested"
    nested.mkdir(parents=True)
    (corpus / "guide.md").write_text("# Guide\n\nSetup the service.\n", encoding="utf-8")
    (nested / "recovery.md").write_text(
        "## Recovery\n\nRestart the worker.\n", encoding="utf-8"
    )
    embedder = FakeEmbedder(dimensions=16)
    store = LocalJsonStore(tmp_path / "index.json")

    count = await ingest_folder(corpus, embedder, store)

    chunks = await store.all_chunks()
    assert count == len(chunks) == 2
    assert [chunk.path for chunk in chunks] == ["guide.md", "nested/recovery.md"]
    assert [chunk.chunk_id for chunk in chunks] == ["guide.md#0", "nested/recovery.md#0"]
    assert all(len(chunk.vector) == 16 for chunk in chunks)
    assert chunks[0].title == "Guide"
    assert chunks[1].heading == "Recovery"


async def test_ingest_folder_embeds_in_batches_of_sixteen(tmp_path: Path) -> None:
    class RecordingEmbedder(FakeEmbedder):
        def __init__(self) -> None:
            super().__init__(dimensions=8)
            self.batch_sizes: list[int] = []

        async def embed(self, texts: list[str]) -> list[list[float]]:
            self.batch_sizes.append(len(texts))
            return await super().embed(texts)

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for index in range(17):
        (corpus / f"{index:02}.md").write_text(f"Document {index}", encoding="utf-8")
    embedder = RecordingEmbedder()
    store = LocalJsonStore(tmp_path / "index.json")

    count = await ingest_folder(corpus, embedder, store)

    assert count == 17
    assert embedder.batch_sizes == [16, 1]
    assert len(await store.all_chunks()) == 17


async def test_ingest_folder_with_no_markdown_returns_zero(tmp_path: Path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "ignored.txt").write_text("not markdown", encoding="utf-8")

    count = await ingest_folder(corpus, FakeEmbedder(), LocalJsonStore(tmp_path / "index.json"))

    assert count == 0


async def test_missing_folder_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        await ingest_folder(
            tmp_path / "missing", FakeEmbedder(), LocalJsonStore(tmp_path / "index.json")
        )
