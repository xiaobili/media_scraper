from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

PASSWORD = "correct horse battery"


def create_local_source(client: TestClient, base_path: Path) -> dict:
    response = client.post(
        "/api/v1/sources",
        json={"name": "local", "type": "local", "base_path": str(base_path)},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def make_admin(client: TestClient) -> TestClient:
    response = client.post(
        "/api/v1/setup",
        json={"username": "admin", "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200, me.text
    client.headers["X-CSRF-Token"] = me.json()["data"]["csrf_token"]
    return client


@pytest.fixture
def browse_root(tmp_path: Path) -> Path:
    root = tmp_path / "browse"
    root.mkdir()
    return root


@pytest.fixture
def rooted_client(tmp_path: Path, browse_root: Path) -> Iterator[TestClient]:
    settings = Settings(
        data_dir=tmp_path / "data",
        argon2_time_cost=1,
        argon2_memory_cost=1024,
        argon2_parallelism=1,
        login_max_attempts=10,
        browse_roots=str(browse_root),
    )
    with TestClient(create_app(settings)) as client:
        yield make_admin(client)


def test_local_source_entries_list_direct_children(
    admin_client: TestClient, media_root: Path
) -> None:
    (media_root / "tv").mkdir()
    (media_root / "movies").mkdir()
    (media_root / "tv" / "Show").mkdir()
    (media_root / "note.txt").write_text("x", encoding="utf-8")
    source = create_local_source(admin_client, media_root)

    response = admin_client.get(
        f"/api/v1/sources/{source['id']}/entries",
        params={"path": str(media_root)},
    )

    assert response.status_code == 200, response.text
    entries = response.json()["data"]
    assert [entry["name"] for entry in entries] == ["movies", "tv"]
    assert all(entry["is_dir"] is True for entry in entries)
    assert entries[0]["path"] == str(media_root / "movies")


def test_local_source_entries_include_files_when_requested(
    admin_client: TestClient, media_root: Path
) -> None:
    (media_root / "tv").mkdir()
    (media_root / "note.txt").write_text("x", encoding="utf-8")
    source = create_local_source(admin_client, media_root)

    response = admin_client.get(
        f"/api/v1/sources/{source['id']}/entries",
        params={"path": str(media_root), "dirs_only": False},
    )

    assert response.status_code == 200, response.text
    entries = response.json()["data"]
    assert [entry["name"] for entry in entries] == ["tv", "note.txt"]
    assert entries[1]["is_dir"] is False


def test_local_source_entries_reject_path_outside_base(
    admin_client: TestClient, media_root: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    source = create_local_source(admin_client, media_root)

    response = admin_client.get(
        f"/api/v1/sources/{source['id']}/entries",
        params={"path": str(outside)},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_local_source_entries_reject_missing_path(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)

    response = admin_client.get(
        f"/api/v1/sources/{source['id']}/entries",
        params={"path": str(media_root / "missing")},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


@respx.mock
def test_openlist_source_entries_list_directories(admin_client: TestClient) -> None:
    created = admin_client.post(
        "/api/v1/sources",
        json={
            "name": "openlist",
            "type": "openlist",
            "base_url": "http://nas:5244",
            "auth_mode": "token",
            "token": "jwt-token",
        },
    )
    assert created.status_code == 200, created.text
    source_id = created.json()["data"]["id"]

    def list_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["path"] == "/media"
        return httpx.Response(
            200,
            json={
                "code": 200,
                "data": {
                    "content": [
                        {
                            "name": "tv",
                            "is_dir": True,
                            "size": 0,
                            "modified": "2025-10-20T15:30:00+08:00",
                        },
                        {
                            "name": "a.mkv",
                            "is_dir": False,
                            "size": 10,
                            "modified": "2025-10-20T15:30:00+08:00",
                        },
                    ],
                    "total": 2,
                },
            },
        )

    respx.post("http://nas:5244/api/fs/list").mock(side_effect=list_handler)

    response = admin_client.get(
        f"/api/v1/sources/{source_id}/entries",
        params={"path": "/media"},
    )

    assert response.status_code == 200, response.text
    entries = response.json()["data"]
    assert [(entry["name"], entry["path"]) for entry in entries] == [("tv", "/media/tv")]


def test_server_entries_respect_browse_roots(rooted_client: TestClient, browse_root: Path) -> None:
    (browse_root / "tv").mkdir()
    (browse_root / "movies").mkdir()
    (browse_root / "note.txt").write_text("x", encoding="utf-8")

    response = rooted_client.get(
        "/api/v1/fs/entries",
        params={"path": str(browse_root)},
    )

    assert response.status_code == 200, response.text
    entries = response.json()["data"]
    assert [entry["name"] for entry in entries] == ["movies", "tv"]
    assert all(entry["is_dir"] is True for entry in entries)


def test_server_entries_reject_path_outside_browse_roots(
    rooted_client: TestClient, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()

    response = rooted_client.get(
        "/api/v1/fs/entries",
        params={"path": str(outside)},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001
