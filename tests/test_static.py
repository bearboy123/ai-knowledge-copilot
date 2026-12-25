from fastapi import FastAPI
from fastapi.testclient import TestClient

from copilot.api.static import mount_web


def _app_with_health() -> FastAPI:
    app = FastAPI()

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


def test_mount_serves_built_web_at_root(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>copilot</html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    app = _app_with_health()

    assert mount_web(app, dist) is True

    client = TestClient(app)
    assert "copilot" in client.get("/").text
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/api/health").json() == {"status": "ok"}


def test_mount_is_skipped_when_directory_is_missing(tmp_path):
    app = _app_with_health()

    assert mount_web(app, tmp_path / "missing") is False

    client = TestClient(app)
    assert client.get("/").status_code == 404
    assert client.get("/api/health").status_code == 200
