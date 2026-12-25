"""Deterministic offline LLM for tests and local development."""

import re
from collections.abc import AsyncIterator

from copilot.llm.base import LLMResult, Message

_SOURCE_ONE = re.compile(r'<source\s+id="1"[^>]*>(.*?)</source\s*>', re.DOTALL)
_SOURCE_TWO = re.compile(r'<source\s+id="2"[^>]*>.*?</source\s*>', re.DOTALL)


class FakeLLM:
    async def complete(self, messages: list[Message]) -> LLMResult:
        text = self._answer(messages)
        prompt_tokens = sum(len(message.content.split()) for message in messages)
        return LLMResult(
            text=text,
            prompt_tokens=prompt_tokens,
            completion_tokens=len(text.split()),
        )

    async def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        text = (await self.complete(messages)).text
        words = text.split()
        for index, word in enumerate(words):
            yield word + (" " if index < len(words) - 1 else "")

    @staticmethod
    def _answer(messages: list[Message]) -> str:
        last_user = next((message.content for message in reversed(messages) if message.role == "user"), "")
        first_source = _SOURCE_ONE.search(last_user)
        if first_source is None:
            return "I don't know."

        source_text = first_source.group(1).strip()
        if not source_text:
            return "I don't know."
        first_sentence = re.split(r"(?<=[.!?])\s+", source_text, maxsplit=1)[0].strip()
        if not first_sentence:
            return "I don't know."

        answer = f"Based on the documentation: {first_sentence} [1]"
        if _SOURCE_TWO.search(last_user):
            answer += " [2]"
        return answer