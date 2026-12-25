import pytest

from copilot.llm.base import LLM, LLMResult, Message
from copilot.llm.fake import FakeLLM


@pytest.mark.parametrize(
    ("messages", "expected"),
    [
        (
            [Message("user", "Question?\n<source id=\"1\">The service retries twice. It then exits.</source>")],
            "Based on the documentation: The service retries twice. [1]",
        ),
        (
            [
                Message(
                    "user",
                    '<source id="1" title="First">Booking conflicts happen. Check the calendar.</source>'
                    '<source id="2" title="Second">Then notify the owner.</source>',
                )
            ],
            "Based on the documentation: Booking conflicts happen. [1] [2]",
        ),
        ([Message("user", "Question without retrieved sources")], "I don't know."),
        (
            [Message("user", '<source id="2">Only a second numbered source.</source>')],
            "I don't know.",
        ),
    ],
)
async def test_complete_returns_expected_text(
    messages: list[Message], expected: str
) -> None:
    result = await FakeLLM().complete(messages)
    assert result.text == expected


async def test_complete_counts_prompt_and_completion_words() -> None:
    messages = [Message("system", "Use sources."), Message("user", "Question?")]

    result = await FakeLLM().complete(messages)

    assert isinstance(result, LLMResult)
    assert result.prompt_tokens == 3
    assert result.completion_tokens == len(result.text.split())


async def test_stream_yields_answer_word_by_word_and_reconstructs_text() -> None:
    messages = [Message("user", '<source id="1">Check the deployment status.</source>')]
    llm = FakeLLM()

    result = await llm.complete(messages)
    chunks = [chunk async for chunk in llm.stream(messages)]

    assert all(chunk.strip() for chunk in chunks)
    assert all(len(chunk.split()) == 1 for chunk in chunks)
    assert "".join(chunks) == result.text


def test_fake_llm_satisfies_protocol_shape() -> None:
    llm: LLM = FakeLLM()
    assert callable(llm.complete)
    assert callable(llm.stream)


async def test_last_user_message_is_used() -> None:
    messages = [
        Message("user", '<source id="1">Wrong earlier source.</source>'),
        Message("assistant", "A previous answer."),
        Message("user", '<source id="1">Current source is authoritative.</source>'),
    ]

    result = await FakeLLM().complete(messages)

    assert result.text == "Based on the documentation: Current source is authoritative. [1]"


async def test_empty_messages_refuse() -> None:
    result = await FakeLLM().complete([])
    assert result.text == "I don't know."
