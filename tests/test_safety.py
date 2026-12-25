import json
from collections.abc import Iterator

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from copilot.api.app import app, get_content_checker, get_rag_dependencies
from copilot.config import Settings
from copilot.embeddings.fake import FakeEmbedder
from copilot.llm.fake import FakeLLM
from copilot.rag.pipeline import AnswerDependencies
from copilot.safety import (
    AzureContentSafetyChecker,
    NoopChecker,
    build_content_checker,
)
from copilot.store.local import LocalJsonStore

ENDPOINT = "https://safety.example.com"
ANALYZE_URL = f"{ENDPOINT}/contentsafety/text:analyze"


def _analysis(*severities: int) -> dict[str, object]:
    categories = ["Hate", "SelfHarm", "Sexual", "Violence"]
    return {
        "blocklistsMatchResults": [],
        "categoriesAnalysis": [
            {"category": category, "severity": severity}
            for category, severity in zip(categories, severities, strict=True)
        ],
    }


async def test_azure_checker_allows_text_when_all_severities_are_low() -> None:
    checker = AzureContentSafetyChecker(ENDPOINT, "test-key")
    with respx.mock(assert_all_called=True) as router:
        route = router.post(ANALYZE_URL).mock(
            return_value=httpx.Response(200, json=_analysis(0, 0, 0, 0))
        )

        allowed = await checker.check("How do I rotate a key?")

    assert allowed is True
    sent = route.calls.last.request
    assert sent.url.params["api-version"] == "2024-09-01"
    assert sent.headers["Ocp-Apim-Subscription-Key"] == "test-key"
    assert json.loads(sent.read()) == {"text": "How do I rotate a key?"}


@pytest.mark.parametrize(
    ("severity", "allowed"),
    [(0, True), (3, True), (4, False), (6, False)],
)
async def test_azure_checker_blocks_when_any_category_reaches_severity_4(
    severity: int, allowed: bool
) -> None:
    checker = AzureContentSafetyChecker(ENDPOINT, "test-key")
    with respx.mock(assert_all_called=True) as router:
        router.post(ANALYZE_URL).mock(
            return_value=httpx.Response(200, json=_analysis(0, 0, 0, severity))
        )

        assert await checker.check("some question") is allowed


async def test_azure_checker_blocks_when_service_returns_error() -> None:
    checker = AzureContentSafetyChecker(ENDPOINT, "test-key")
    with respx.mock(assert_all_called=True) as router:
        router.post(ANALYZE_URL).mock(return_value=httpx.Response(503))

        assert await checker.check("some question") is False


async def test_azure_checker_blocks_when_service_is_unreachable() -> None:
    checker = AzureContentSafetyChecker(ENDPOINT, "test-key")
    with respx.mock(assert_all_called=True) as router:
        router.post(ANALYZE_URL).mock(side_effect=httpx.ConnectError("service down"))

        assert await checker.check("some question") is False


async def test_azure_checker_blocks_on_malformed_response() -> None:
    checker = AzureContentSafetyChecker(ENDPOINT, "test-key")
    with respx.mock(assert_all_called=True) as router:
        router.post(ANALYZE_URL).mock(return_value=httpx.Response(200, json={"unexpected": 1}))

        assert await checker.check("some question") is False


async def test_noop_checker_allows_everything() -> None:
    assert await NoopChecker().check("anything at all") is True


def test_build_checker_is_noop_without_endpoint() -> None:
    checker = build_content_checker(Settings(content_safety_endpoint=""))

    assert isinstance(checker, NoopChecker)


def test_build_checker_uses_azure_when_endpoint_is_set() -> None:
    settings = Settings(content_safety_endpoint=ENDPOINT, content_safety_key="test-key")

    checker = build_content_checker(settings)

    assert isinstance(checker, AzureContentSafetyChecker)


class RecordingChecker:
    def __init__(self, allowed: bool) -> None:
        self.allowed = allowed
        self.seen: list[str] = []

    async def check(self, text: str) -> bool:
        self.seen.append(text)
        return self.allowed


@pytest.fixture
def make_client(tmp_path) -> Iterator[object]:
    dependencies = AnswerDependencies(
        FakeEmbedder(), LocalJsonStore(tmp_path / "index.json"), FakeLLM(), min_relevance=0.1
    )
    app.dependency_overrides[get_rag_dependencies] = lambda: dependencies
    try:

        def _make(allowed: bool) -> tuple[TestClient, RecordingChecker]:
            checker = RecordingChecker(allowed)
            app.dependency_overrides[get_content_checker] = lambda: checker
            return TestClient(app), checker

        yield _make
    finally:
        app.dependency_overrides.pop(get_rag_dependencies, None)
        app.dependency_overrides.pop(get_content_checker, None)


def test_chat_allowed_question_is_answered_and_checked(make_client) -> None:
    client, checker = make_client(allowed=True)

    response = client.post("/api/chat", json={"question": "How do I check reservations?"})

    assert response.status_code == 200
    assert checker.seen == ["How do I check reservations?"]


def test_chat_blocked_question_returns_generic_400(make_client) -> None:
    client, _ = make_client(allowed=False)

    response = client.post("/api/chat", json={"question": "something unsafe"})

    assert response.status_code == 400
    assert response.json() == {"detail": "Question could not be processed."}


def test_chat_stream_blocked_question_returns_generic_400(make_client) -> None:
    client, _ = make_client(allowed=False)

    response = client.post("/api/chat/stream", json={"question": "something unsafe"})

    assert response.status_code == 400
    assert response.json() == {"detail": "Question could not be processed."}
