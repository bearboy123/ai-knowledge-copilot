"""Azure OpenAI embeddings over REST, sent in batches of up to 16 inputs."""

import asyncio

import httpx

from copilot.http_retry import DEFAULT_TIMEOUT_SECONDS, Sleep, send_with_retry

EMBED_BATCH_SIZE = 16


class AzureOpenAIEmbedder:
    def __init__(
        self,
        endpoint: str,
        api_key: str,
        deployment: str,
        api_version: str,
        dimensions: int = 1536,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self.dimensions = dimensions
        self._url = f"{endpoint.rstrip('/')}/openai/deployments/{deployment}/embeddings"
        self._params = {"api-version": api_version}
        self._headers = {"api-key": api_key}
        self._sleep = sleep

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
            for start in range(0, len(texts), EMBED_BATCH_SIZE):
                batch = texts[start : start + EMBED_BATCH_SIZE]
                vectors.extend(await self._embed_batch(client, batch))
        return vectors

    async def _embed_batch(self, client: httpx.AsyncClient, batch: list[str]) -> list[list[float]]:
        response = await send_with_retry(
            lambda: client.post(
                self._url, params=self._params, headers=self._headers, json={"input": batch}
            ),
            self._sleep,
        )
        response.raise_for_status()
        items = sorted(response.json()["data"], key=lambda item: item["index"])
        vectors = [item["embedding"] for item in items]
        if len(vectors) != len(batch) or any(len(v) != self.dimensions for v in vectors):
            raise ValueError("embedding response does not match the request")
        return vectors
