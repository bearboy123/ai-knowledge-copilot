"""Keep only citations that refer to a retrieved source."""

import re

_CITATION = re.compile(r"\s*\[(\d+)\]")


def parse_citations(text: str, n_sources: int) -> tuple[str, list[int]]:
    valid_ids: list[int] = []

    def replace(match: re.Match[str]) -> str:
        citation_id = int(match.group(1))
        if 1 <= citation_id <= n_sources:
            if citation_id not in valid_ids:
                valid_ids.append(citation_id)
            return match.group(0)
        return ""

    clean_text = _CITATION.sub(replace, text).strip()
    return clean_text, valid_ids