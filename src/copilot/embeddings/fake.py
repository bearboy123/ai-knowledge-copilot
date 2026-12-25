"""Offline embedder: hashed bag-of-words, L2-normalised. No network, deterministic."""

import hashlib
import math
import re

_WORD = re.compile(r"[^\W\d_]+")

# Function words appear in almost every runbook, so counting them makes unrelated
# questions look relevant. Dropped from the vectors only; BM25 keeps every token.
_STOPWORDS = frozenset(
    {
        "a", "about", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
        "for", "from", "give", "how", "i", "if", "in", "is", "it", "me", "my", "no", "not",
        "of", "on", "or", "should", "so", "that", "the", "this", "to", "was", "were", "what",
        "when", "where", "which", "who", "why", "will", "with", "write",
    }
)


def tokenize(text: str) -> list[str]:
    return _WORD.findall(text.lower())


class FakeEmbedder:
    def __init__(self, dimensions: int = 4096) -> None:
        if dimensions <= 0:
            raise ValueError("dimensions must be positive")
        self.dimensions = dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in tokenize(text):
            if token in _STOPWORDS:
                continue
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            vector[int.from_bytes(digest[:8], "big") % self.dimensions] += 1.0
        norm = math.sqrt(sum(x * x for x in vector))
        if norm == 0.0:
            return vector
        return [x / norm for x in vector]
