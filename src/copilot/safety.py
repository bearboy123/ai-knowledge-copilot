from typing import Protocol

import httpx

from copilot.config import Settings

CONTENT_SAFETY_API_VERSION = "2024-09-01"
BLOCK_SEVERITY = 4
REQUEST_TIMEOUT_SECONDS = 5.0


class ContentChecker(Protocol):
    async def check(self, text: str) -> bool:
        """Return True when the text may be processed."""
        ...


class NoopChecker:
    async def check(self, text: str) -> bool:
        return True


class AzureContentSafetyChecker:
    def __init__(self, endpoint: str, key: str) -> None:
        self._url = f"{endpoint.rstrip('/')}/contentsafety/text:analyze"
        self._key = key

    async def check(self, text: str) -> bool:
        # Fail closed: any transport, status, or payload error blocks the text.
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
                response = await client.post(
                    self._url,
                    params={"api-version": CONTENT_SAFETY_API_VERSION},
                    headers={"Ocp-Apim-Subscription-Key": self._key},
                    json={"text": text},
                )
                response.raise_for_status()
                analysis = response.json()["categoriesAnalysis"]
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return False
        if not analysis:
            return False
        return all(int(item["severity"]) < BLOCK_SEVERITY for item in analysis)


def build_content_checker(settings: Settings) -> ContentChecker:
    if not settings.content_safety_endpoint:
        return NoopChecker()
    return AzureContentSafetyChecker(
        settings.content_safety_endpoint,
        settings.content_safety_key.get_secret_value(),
    )
