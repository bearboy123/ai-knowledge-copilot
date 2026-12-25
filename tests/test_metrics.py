from fastapi.testclient import TestClient

from copilot.api.app import app


def test_metrics_exposes_request_counter_after_one_request() -> None:
    client = TestClient(app)
    client.get("/api/health")

    body = client.get("/metrics").text

    assert 'http_requests_total{app="copilot",route="/api/health",status="200"}' in body


def test_unknown_paths_are_counted_under_unmatched_route() -> None:
    client = TestClient(app)
    client.get("/no/such/path/123")

    body = client.get("/metrics").text

    assert 'http_requests_total{app="copilot",route="unmatched",status="404"}' in body
