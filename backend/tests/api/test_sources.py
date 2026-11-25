from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def create_local_source(client: TestClient, base_path: Path, name: str = "local") -> dict:
    response = client.post(
        "/api/v1/sources",
        json={"name": name, "type": "local", "base_path": str(base_path)},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def create_library(client: TestClient, endpoint_id: int, root: Path, name: str = "TV") -> dict:
    response = client.post(
        "/api/v1/libraries",
        json={
            "name": name,
            "endpoint_id": endpoint_id,
            "root_path": str(root),
            "media_type": "tv",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_create_list_get_and_update_local_source(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)

    assert source["type"] == "local"
    assert source["base_path"] == str(media_root)
    assert "credentials" not in source

    listed = admin_client.get("/api/v1/sources")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["data"]] == [source["id"]]

    fetched = admin_client.get(f"/api/v1/sources/{source['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["data"]["name"] == "local"

    updated = admin_client.patch(
        f"/api/v1/sources/{source['id']}",
        json={"name": "renamed"},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["name"] == "renamed"


def test_duplicate_source_name_conflicts(admin_client: TestClient, media_root: Path) -> None:
    create_local_source(admin_client, media_root)

    response = admin_client.post(
        "/api/v1/sources",
        json={"name": "local", "type": "local", "base_path": str(media_root)},
    )

    assert response.status_code == 409
    assert response.json()["code"] == 40901


def test_local_connection_test(admin_client: TestClient, media_root: Path) -> None:
    source = create_local_source(admin_client, media_root)

    response = admin_client.post(f"/api/v1/sources/{source['id']}/test")

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["ok"] is True
    assert body["capabilities"]["can_list"] is True


def test_local_preflight_marks_source_writable(
    admin_client: TestClient, media_root: Path
) -> None:
    root = media_root / "tv"
    root.mkdir()
    source = create_local_source(admin_client, media_root)

    response = admin_client.post(
        f"/api/v1/sources/{source['id']}/preflight",
        json={"root_path": str(root)},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["writable"] is True
    assert body["capabilities"]["can_write"] is True
    assert body["capabilities"]["can_upload"] is True

    fetched = admin_client.get(f"/api/v1/sources/{source['id']}")
    assert fetched.json()["data"]["writable"] is True


def test_preflight_rejects_path_outside_source_base(
    admin_client: TestClient, media_root: Path, tmp_path: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    outside = tmp_path / "outside"
    outside.mkdir()

    response = admin_client.post(
        f"/api/v1/sources/{source['id']}/preflight",
        json={"root_path": str(outside)},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_delete_source_referenced_by_library_conflicts(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()
    create_library(admin_client, source["id"], root)

    response = admin_client.delete(f"/api/v1/sources/{source['id']}")

    assert response.status_code == 409
    assert response.json()["code"] == 40901


def test_openlist_source_never_exposes_credentials(admin_client: TestClient) -> None:
    response = admin_client.post(
        "/api/v1/sources",
        json={
            "name": "openlist",
            "type": "openlist",
            "base_url": "http://nas:5244",
            "auth_mode": "token",
            "token": "super-secret-token",
        },
    )

    assert response.status_code == 200, response.text
    assert "super-secret-token" not in response.text

    source_id = response.json()["data"]["id"]
    with admin_client.app.state.database.read() as connection:
        blob = connection.exec_driver_sql(
            "SELECT credentials_enc FROM source_endpoints WHERE id = ?", (source_id,)
        ).scalar_one()
    assert blob is not None
    assert b"super-secret-token" not in blob


def test_source_creation_requires_csrf(
    auth_client_without_csrf: TestClient, media_root: Path
) -> None:
    response = auth_client_without_csrf.post(
        "/api/v1/sources",
        json={"name": "local", "type": "local", "base_path": str(media_root)},
    )

    assert response.status_code == 403
    assert response.json()["code"] == 40301


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses permission checks")
def test_preflight_syncs_library_writable(
    admin_client: TestClient, media_root: Path
) -> None:
    root = media_root / "tv"
    root.mkdir()
    source = create_local_source(admin_client, media_root)
    library = create_library(admin_client, source["id"], root)

    preflight = admin_client.post(
        f"/api/v1/sources/{source['id']}/preflight",
        json={"root_path": str(root)},
    )
    assert preflight.status_code == 200, preflight.text
    assert preflight.json()["data"]["writable"] is True

    fetched = admin_client.get("/api/v1/libraries").json()["data"][0]
    assert fetched["effective_writable"] is True
    assert fetched["read_only_reason"] is None
    with admin_client.app.state.database.read() as connection:
        writable = connection.exec_driver_sql(
            "SELECT writable FROM libraries WHERE id = ?", (library["id"],)
        ).scalar_one()
    assert writable == 1

    original_mode = stat.S_IMODE(root.stat().st_mode)
    try:
        os.chmod(root, 0o555)
        preflight = admin_client.post(
            f"/api/v1/sources/{source['id']}/preflight",
            json={"root_path": str(root)},
        )
        assert preflight.status_code == 200, preflight.text
        assert preflight.json()["data"]["writable"] is False

        fetched = admin_client.get("/api/v1/libraries").json()["data"][0]
        assert fetched["effective_writable"] is False
        assert fetched["read_only_reason"]
        with admin_client.app.state.database.read() as connection:
            writable = connection.exec_driver_sql(
                "SELECT writable FROM libraries WHERE id = ?", (library["id"],)
            ).scalar_one()
        assert writable == 0
    finally:
        os.chmod(root, original_mode)
