import json

import httpx
import pytest
import respx

from copilot.llm.azure_openai import AzureOpenAILLM
from copilot.llm.base import LLMResult, Message

ENDPOINT = "https://aoai.example.com"
CHAT_URL = f"{ENDPOINT}/openai/deployments/chat-deploy/chat/completions"
MESSAGES = [
    Message("system", "Be brief."),
    Message("user", "How do I check reservations?"),
]


class RecordingSleep:
    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        self.delays.append(delay)


def _llm(sleep: RecordingSleep) -> AzureOpenAILLM:
    return AzureOpenAILLM(ENDPOINT, "test-key", "chat-deploy", "2024-06-01", sleep=sleep)


def _completion(text: str) -> dict[str, object]:
    return {
        "choices": [{"message": {"role": "assistant", "content": text}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 5},
    }


def _sse(*deltas: str) -> bytes:
    chunks = [{"choices": []}] + [{"choices": [{"delta": {"content": d}}]} for d in deltas]
    lines = [f"data: {json.dumps(chunk)}\n\n" for chunk in chunks]
    lines.append("data: [DONE]\n\n")
    return "".join(lines).encode()


async def test_complete_sends_key_version_and_messages_and_parses_result() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        route = router.post(CHAT_URL).mock(
            return_value=httpx.Response(200, json=_completion("Check conflicts first."))
        )

        result = await _llm(sleep).complete(MESSAGES)

    assert result == LLMResult(text="Check conflicts first.", prompt_tokens=12, completion_tokens=5)
    sent = route.calls.last.request
    assert sent.headers["api-key"] == "test-key"
    assert sent.url.params["api-version"] == "2024-06-01"
    assert json.loads(sent.read()) == {
        "messages": [
            {"role": "system", "content": "Be brief."},
            {"role": "user", "content": "How do I check reservations?"},
        ],
        "max_tokens": 500,
    }
    assert sleep.delays == []


async def test_stream_yields_content_deltas_until_done() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        route = router.post(CHAT_URL).mock(
            return_value=httpx.Response(200, content=_sse("Check ", "conflicts."))
        )

        tokens = [token async for token in _llm(sleep).stream(MESSAGES)]

    assert tokens == ["Check ", "conflicts."]
    body = json.loads(route.calls.last.request.read())
    assert body["stream"] is True
    assert body["max_tokens"] == 500


async def test_complete_honours_retry_after_on_429() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        router.post(CHAT_URL).mock(
            side_effect=[
                httpx.Response(429, headers={"retry-after": "2"}),
                httpx.Response(200, json=_completion("ok")),
            ]
        )

        result = await _llm(sleep).complete(MESSAGES)

    assert result.text == "ok"
    assert sleep.delays == [2.0]


async def test_complete_backs_off_exponentially_on_5xx() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        router.post(CHAT_URL).mock(
            side_effect=[
                httpx.Response(503),
                httpx.Response(500),
                httpx.Response(502),
                httpx.Response(200, json=_completion("ok")),
            ]
        )

        await _llm(sleep).complete(MESSAGES)

    assert sleep.delays == [1.0, 2.0, 4.0]


async def test_complete_gives_up_after_three_retries() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        route = router.post(CHAT_URL).mock(side_effect=[httpx.Response(503) for _ in range(4)])

        with pytest.raises(httpx.HTTPStatusError):
            await _llm(sleep).complete(MESSAGES)

    assert route.call_count == 4
    assert sleep.delays == [1.0, 2.0, 4.0]


async def test_complete_does_not_retry_client_errors() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        route = router.post(CHAT_URL).mock(return_value=httpx.Response(400))

        with pytest.raises(httpx.HTTPStatusError):
            await _llm(sleep).complete(MESSAGES)

    assert route.call_count == 1
    assert sleep.delays == []


async def test_stream_retries_when_opening_the_stream_is_throttled() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        router.post(CHAT_URL).mock(
            side_effect=[
                httpx.Response(429, headers={"retry-after": "1"}),
                httpx.Response(200, content=_sse("ok")),
            ]
        )

        tokens = [token async for token in _llm(sleep).stream(MESSAGES)]

    assert tokens == ["ok"]
    assert sleep.delays == [1.0]


async def test_requests_use_configured_max_tokens() -> None:
    llm = AzureOpenAILLM(
        ENDPOINT, "test-key", "chat-deploy", "2024-06-01", max_tokens=50, sleep=RecordingSleep()
    )
    with respx.mock(assert_all_called=True) as router:
        route = router.post(CHAT_URL).mock(return_value=httpx.Response(200, json=_completion("ok")))

        await llm.complete(MESSAGES)

    assert json.loads(route.calls.last.request.read())["max_tokens"] == 50
