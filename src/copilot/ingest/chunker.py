"""Split Markdown into heading-aware chunks with a size limit and overlap."""

import re
from dataclasses import dataclass
from pathlib import PurePath

_HEADING = re.compile(r"^(#{1,3})\s+(.+?)(?:\s+#+)?\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_SEP = "\n\n"


@dataclass(frozen=True, slots=True)
class Chunk:
    id: str
    path: str
    title: str
    heading: str
    text: str


@dataclass(slots=True)
class _Section:
    heading: str
    lines: list[str]
    has_heading_line: bool


def chunk_markdown(
    path: str, text: str, max_chars: int = 1200, overlap: int = 150
) -> list[Chunk]:
    if overlap < 0 or max_chars - overlap - len(_SEP) <= 0:
        raise ValueError("need overlap >= 0 and overlap + 2 < max_chars")

    sections, title = _split_sections(text)
    title = title or PurePath(path).name

    chunks: list[Chunk] = []
    for section in sections:
        body = "\n".join(section.lines).strip()
        content_lines = section.lines[1:] if section.has_heading_line else section.lines
        if not "\n".join(content_lines).strip():
            continue
        for part in _split_long(body, max_chars, overlap):
            chunks.append(
                Chunk(
                    id=f"{path}#{len(chunks)}",
                    path=path,
                    title=title,
                    heading=section.heading,
                    text=part,
                )
            )
    return chunks


def _split_sections(text: str) -> tuple[list[_Section], str | None]:
    sections = [_Section(heading="", lines=[], has_heading_line=False)]
    title: str | None = None
    in_fence = False
    for line in text.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
        match = None if in_fence else _HEADING.match(line)
        if match:
            level, heading = len(match.group(1)), match.group(2)
            if level == 1 and title is None:
                title = heading
            sections.append(_Section(heading=heading, lines=[line], has_heading_line=True))
        else:
            sections[-1].lines.append(line)
    return sections, title


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    # Each unit must fit after the carried-over overlap and separator.
    unit_max = max_chars - overlap - len(_SEP)
    units: list[str] = []
    for paragraph in _PARAGRAPH_BREAK.split(text):
        paragraph = paragraph.strip()
        units.extend(paragraph[i : i + unit_max] for i in range(0, len(paragraph), unit_max))

    parts: list[str] = []
    current = ""
    for unit in units:
        candidate = f"{current}{_SEP}{unit}" if current else unit
        if len(candidate) <= max_chars:
            current = candidate
            continue
        parts.append(current)
        carry = current[-overlap:] if overlap else ""
        current = f"{carry}{_SEP}{unit}" if carry else unit
    parts.append(current)
    return parts
