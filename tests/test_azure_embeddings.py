import json

import httpx
import pytest
import respx

from copilot.embeddings.azure_openai import AzureOpenAIEmbedder

ENDPOINT = "https://aoai.example.com"
EMBED_URL = f"{ENDPOINT}/openai/deployments/embed-deploy/embeddings"


class RecordingSleep:
    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        self.delays.append(delay)


def _embedder(sleep: RecordingSleep, dimensions: int = 2) -> AzureOpenAIEmbedder:
    return AzureOpenAIEmbedder(
        ENDPOINT, "test-key", "embed-deploy", "2024-06-01", dimensions=dimensions, sleep=sleep
    )


def _echo(request: httpx.Request) -> httpx.Response:
    inputs = json.loads(request.read())["input"]
    # Returned in reverse order so the adapter must sort by index.
    data = [
        {"index": index, "embedding": [float(len(text)), 1.0]}
        for index, text in reversed(list(enumerate(inputs)))
    ]
    return httpx.Response(200, json={"data": data})


async def test_embed_batches_of_sixteen_and_keeps_input_order() -> None:
    sleep = RecordingSleep()
    texts = [f"text {i}" for i in range(20)]
    with respx.mock(assert_all_called=True) as router:
        route = router.post(EMBED_URL).mock(side_effect=_echo)

        vectors = await _embedder(sleep).embed(texts)

    assert vectors == [[float(len(text)), 1.0] for text in texts]
    assert route.call_count == 2
    batch_sizes = [len(json.loads(call.request.read())["input"]) for call in route.calls]
    assert batch_sizes == [16, 4]
    sent = route.calls.last.request
    assert sent.headers["api-key"] == "test-key"
    assert sent.url.params["api-version"] == "2024-06-01"


async def test_embed_empty_list_makes_no_request() -> None:
    sleep = RecordingSleep()
    with respx.mock() as router:
        vectors = await _embedder(sleep).embed([])

    assert vectors == []
    assert router.calls.call_count == 0


async def test_embed_honours_retry_after_on_429() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        router.post(EMBED_URL).mock(
            side_effect=[
                httpx.Response(429, headers={"retry-after": "3"}),
                _echo,
            ]
        )

        vectors = await _embedder(sleep).embed(["a"])

    assert vectors == [[1.0, 1.0]]
    assert sleep.delays == [3.0]


async def test_embed_backs_off_exponentially_on_5xx_then_gives_up() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        route = router.post(EMBED_URL).mock(side_effect=[httpx.Response(500) for _ in range(4)])

        with pytest.raises(httpx.HTTPStatusError):
            await _embedder(sleep).embed(["a"])

    assert route.call_count == 4
    assert sleep.delays == [1.0, 2.0, 4.0]


async def test_embed_rejects_vectors_with_wrong_dimensions() -> None:
    sleep = RecordingSleep()
    with respx.mock(assert_all_called=True) as router:
        router.post(EMBED_URL).mock(side_effect=_echo)

        with pytest.raises(ValueError):
            await _embedder(sleep, dimensions=3).embed(["a"])
