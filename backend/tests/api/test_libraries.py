from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from tests.api.test_sources import create_library, create_local_source


def test_create_and_list_library(admin_client: TestClient, media_root: Path) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()

    library = create_library(admin_client, source["id"], root)

    assert library["endpoint_id"] == source["id"]
    assert library["root_path"] == str(root)
    assert library["media_type"] == "tv"
    assert library["default_provider"] == "tmdb"
    assert library["language"] == "zh-CN"

    listed = admin_client.get("/api/v1/libraries")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["data"]] == [library["id"]]


def test_library_root_must_be_inside_local_source(
    admin_client: TestClient, media_root: Path, tmp_path: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    outside = tmp_path / "outside"
    outside.mkdir()

    response = admin_client.post(
        "/api/v1/libraries",
        json={
            "name": "bad",
            "endpoint_id": source["id"],
            "root_path": str(outside),
            "media_type": "tv",
        },
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_overlapping_library_roots_are_rejected(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    nested = root / "shows"
    root.mkdir()
    nested.mkdir()
    create_library(admin_client, source["id"], root)

    response = admin_client.post(
        "/api/v1/libraries",
        json={
            "name": "nested",
            "endpoint_id": source["id"],
            "root_path": str(nested),
            "media_type": "tv",
        },
    )

    assert response.status_code == 409
    assert response.json()["code"] == 40902


def test_update_library_name_and_language(admin_client: TestClient, media_root: Path) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()
    library = create_library(admin_client, source["id"], root)

    response = admin_client.patch(
        f"/api/v1/libraries/{library['id']}",
        json={"name": "TV 2", "language": "en-US"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["name"] == "TV 2"
    assert response.json()["data"]["language"] == "en-US"


def test_delete_library(admin_client: TestClient, media_root: Path) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()
    library = create_library(admin_client, source["id"], root)

    response = admin_client.delete(f"/api/v1/libraries/{library['id']}")

    assert response.status_code == 200
    assert admin_client.get("/api/v1/libraries").json()["data"] == []


def test_library_creation_requires_csrf(
    auth_client_without_csrf: TestClient, media_root: Path
) -> None:
    source_response = auth_client_without_csrf.post(
        "/api/v1/sources",
        json={"name": "local", "type": "local", "base_path": str(media_root)},
        headers={"X-CSRF-Token": "bogus"},
    )
    assert source_response.status_code == 403
