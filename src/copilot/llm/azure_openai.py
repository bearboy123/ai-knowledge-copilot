"""Azure OpenAI chat completions over REST, with optional SSE streaming."""

import asyncio
import json
from collections.abc import AsyncIterator

import httpx

from copilot.http_retry import DEFAULT_TIMEOUT_SECONDS, Sleep, send_with_retry
from copilot.llm.base import LLMResult, Message


class AzureOpenAILLM:
    def __init__(
        self,
        endpoint: str,
        api_key: str,
        deployment: str,
        api_version: str,
        max_tokens: int = 500,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self._url = f"{endpoint.rstrip('/')}/openai/deployments/{deployment}/chat/completions"
        self._params = {"api-version": api_version}
        self._headers = {"api-key": api_key}
        self._max_tokens = max_tokens
        self._sleep = sleep

    async def complete(self, messages: list[Message]) -> LLMResult:
        body = _body(messages, stream=False, max_tokens=self._max_tokens)
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
            response = await send_with_retry(
                lambda: client.post(
                    self._url, params=self._params, headers=self._headers, json=body
                ),
                self._sleep,
            )
        response.raise_for_status()
        data = response.json()
        usage = data.get("usage", {})
        return LLMResult(
            text=data["choices"][0]["message"]["content"] or "",
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
        )

    async def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        body = _body(messages, stream=True, max_tokens=self._max_tokens)
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
            response = await send_with_retry(
                lambda: _open_stream(client, self._url, self._params, self._headers, body),
                self._sleep,
            )
            try:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[len("data:") :].strip()
                    if payload == "[DONE]":
                        break
                    choices = json.loads(payload).get("choices") or []
                    if choices:
                        text = choices[0].get("delta", {}).get("content")
                        if text:
                            yield text
            finally:
                await response.aclose()


async def _open_stream(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, str],
    headers: dict[str, str],
    body: dict[str, object],
) -> httpx.Response:
    request = client.build_request("POST", url, params=params, headers=headers, json=body)
    return await client.send(request, stream=True)


def _body(messages: list[Message], *, stream: bool, max_tokens: int) -> dict[str, object]:
    body: dict[str, object] = {
        "messages": [{"role": message.role, "content": message.content} for message in messages],
        "max_tokens": max_tokens,
    }
    if stream:
        body["stream"] = True
    return body
