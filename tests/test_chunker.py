from itertools import pairwise

import pytest

from copilot.ingest.chunker import Chunk, chunk_markdown


@pytest.mark.parametrize(
    ("name", "path", "text", "expected"),
    [
        ("empty file", "empty.md", "", []),
        ("whitespace only", "blank.md", "  \n\n\t\n", []),
        (
            "no headings",
            "notes.md",
            "First paragraph.\n\nSecond paragraph.\n",
            [
                Chunk(
                    id="notes.md#0",
                    path="notes.md",
                    title="notes.md",
                    heading="",
                    text="First paragraph.\n\nSecond paragraph.",
                )
            ],
        ),
        (
            "several headings",
            "docs/guide.md",
            "# Guide\n\nIntro.\n\n## Step one\n\nDo A.\n\n### Detail\n\nDo B.\n\n## Step two\n\nDo C.\n",
            [
                Chunk("docs/guide.md#0", "docs/guide.md", "Guide", "Guide", "# Guide\n\nIntro."),
                Chunk(
                    "docs/guide.md#1",
                    "docs/guide.md",
                    "Guide",
                    "Step one",
                    "## Step one\n\nDo A.",
                ),
                Chunk("docs/guide.md#2", "docs/guide.md", "Guide", "Detail", "### Detail\n\nDo B."),
                Chunk(
                    "docs/guide.md#3",
                    "docs/guide.md",
                    "Guide",
                    "Step two",
                    "## Step two\n\nDo C.",
                ),
            ],
        ),
        (
            "text before first heading and heading-only title",
            "a.md",
            "Preamble.\n# Title\n## Section\nBody.\n",
            [
                Chunk("a.md#0", "a.md", "Title", "", "Preamble."),
                Chunk("a.md#1", "a.md", "Title", "Section", "## Section\nBody."),
            ],
        ),
        (
            "hash comments inside code fences are not headings",
            "run.md",
            "## Fix\n\n```bash\n# restart the service\nsystemctl restart app\n```\n",
            [
                Chunk(
                    "run.md#0",
                    "run.md",
                    "run.md",
                    "Fix",
                    "## Fix\n\n```bash\n# restart the service\nsystemctl restart app\n```",
                )
            ],
        ),
        (
            "level four heading stays in the section",
            "b.md",
            "## Top\n\nA.\n\n#### Small\n\nB.\n",
            [Chunk("b.md#0", "b.md", "b.md", "Top", "## Top\n\nA.\n\n#### Small\n\nB.")],
        ),
    ],
)
def test_chunk_markdown_table(
    name: str, path: str, text: str, expected: list[Chunk]
) -> None:
    assert chunk_markdown(path, text) == expected, name


@pytest.mark.parametrize(
    ("name", "body", "max_chars", "overlap"),
    [
        (
            "paragraph boundaries",
            "\n\n".join(f"Paragraph {i} " + "word " * 40 for i in range(12)),
            500,
            50,
        ),
        ("single huge paragraph", "x" * 2600, 600, 100),
        ("zero overlap", "\n\n".join("p" * 300 for _ in range(6)), 700, 0),
    ],
)
def test_long_section_is_split_with_overlap(
    name: str, body: str, max_chars: int, overlap: int
) -> None:
    text = f"# Title\n\n## Long\n\n{body}\n"
    chunks = chunk_markdown("long.md", text, max_chars=max_chars, overlap=overlap)

    assert len(chunks) > 1, name
    assert [c.id for c in chunks] == [f"long.md#{i}" for i in range(len(chunks))]
    assert all(c.heading == "Long" and c.title == "Title" for c in chunks)
    assert all(len(c.text) <= max_chars for c in chunks), name
    for prev, nxt in pairwise(chunks):
        if overlap:
            assert nxt.text.startswith(prev.text[-overlap:]), name
    for paragraph in body.split("\n\n"):
        assert any(paragraph.strip()[:40] in c.text for c in chunks), name


def test_invalid_sizes_raise() -> None:
    with pytest.raises(ValueError):
        chunk_markdown("x.md", "text", max_chars=100, overlap=100)
    with pytest.raises(ValueError):
        chunk_markdown("x.md", "text", overlap=-1)
