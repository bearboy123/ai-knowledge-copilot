"""Common LLM message and result types with completion/streaming protocol."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Message:
    role: str
    content: str


@dataclass(frozen=True, slots=True)
class LLMResult:
    text: str
    prompt_tokens: int
    completion_tokens: int


class LLM(Protocol):
    async def complete(self, messages: list[Message]) -> LLMResult: ...

    def stream(self, messages: list[Message]) -> AsyncIterator[str]: ...