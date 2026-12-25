import httpx

from copilot.http_retry import send_with_retry


async def test_retry_after_is_capped_at_ten_seconds() -> None:
    responses = iter([httpx.Response(429, headers={"retry-after": "3600"}), httpx.Response(200)])
    delays: list[float] = []

    async def send() -> httpx.Response:
        return next(responses)

    async def record(delay: float) -> None:
        delays.append(delay)

    response = await send_with_retry(send, sleep=record)

    assert response.status_code == 200
    assert delays == [10.0]
