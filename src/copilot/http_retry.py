"""Retry policy for Azure REST calls: 429 and 5xx, exponential backoff, honours retry-after."""

import asyncio
from collections.abc import Awaitable, Callable

import httpx

DEFAULT_TIMEOUT_SECONDS = 30.0
MAX_RETRIES = 3
BASE_DELAY_SECONDS = 1.0
MAX_RETRY_AFTER_SECONDS = 10.0

Sleep = Callable[[float], Awaitable[None]]


def is_retryable(status_code: int) -> bool:
    return status_code == 429 or status_code >= 500


async def send_with_retry(
    send: Callable[[], Awaitable[httpx.Response]],
    sleep: Sleep = asyncio.sleep,
) -> httpx.Response:
    attempt = 0
    while True:
        response = await send()
        if not is_retryable(response.status_code) or attempt == MAX_RETRIES:
            return response
        delay = _retry_delay(response, attempt)
        await response.aclose()
        await sleep(delay)
        attempt += 1


def _retry_delay(response: httpx.Response, attempt: int) -> float:
    header = response.headers.get("retry-after")
    if header is not None:
        try:
            return min(max(0.0, float(header)), MAX_RETRY_AFTER_SECONDS)
        except ValueError:
            pass
    return BASE_DELAY_SECONDS * (2**attempt)
