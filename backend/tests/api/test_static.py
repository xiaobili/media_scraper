from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import make_settings


def _build_static(tmp_path: Path) -> Path:
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text(
        "<!doctype html><html><body>spa shell</body></html>",
        encoding="utf-8",
    )
    (static / "assets" / "app.js").write_text(
        "console.log('assets-ok')",
        encoding="utf-8",
    )
    return static


def test_spa_fallback_serves_index_for_frontend_routes(tmp_path: Path) -> None:
    static = _build_static(tmp_path)
    app = create_app(make_settings(tmp_path, static_dir=static))

    with TestClient(app) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert "spa shell" in root.text
        assert root.headers["content-type"].startswith("text/html")

        deep = client.get("/libraries/1")
        assert deep.status_code == 200
        assert "spa shell" in deep.text

        asset = client.get("/assets/app.js")
        assert asset.status_code == 200
        assert "assets-ok" in asset.text


def test_spa_fallback_does_not_shadow_api_or_health(tmp_path: Path) -> None:
    static = _build_static(tmp_path)
    app = create_app(make_settings(tmp_path, static_dir=static))

    with TestClient(app) as client:
        api = client.get("/api/v1/libraries")
        assert api.status_code == 401
        assert api.json()["code"] == 40101
        assert "spa shell" not in api.text

        docs = client.get("/api/docs")
        assert docs.status_code == 200
        assert "spa shell" not in docs.text

        health = client.get("/healthz")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert "spa shell" not in health.text

        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        assert "spa shell" not in openapi.text


def test_spa_fallback_rejects_path_traversal(tmp_path: Path) -> None:
    static = _build_static(tmp_path)
    (tmp_path / "secret.txt").write_text("top-secret", encoding="utf-8")
    app = create_app(make_settings(tmp_path, static_dir=static))

    with TestClient(app) as client:
        response = client.get("/..%2Fsecret.txt")
        assert response.status_code == 404
        assert "top-secret" not in response.text


def test_no_static_dir_keeps_frontend_routes_404(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path, static_dir=None))

    with TestClient(app) as client:
        response = client.get("/libraries/1")
        assert response.status_code == 404
