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


def test_library_includes_stats_and_effective_writable(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()

    library = create_library(admin_client, source["id"], root)

    assert library["stats"] == {
        "series": 0,
        "episodes": 0,
        "unrecognized": 0,
        "review_pending": 0,
        "missing_files": 0,
    }
    assert library["effective_writable"] is False
    assert isinstance(library["read_only_reason"], str)
    assert library["read_only_reason"]

    listed = admin_client.get("/api/v1/libraries").json()["data"][0]
    assert listed["stats"] == library["stats"]
    assert listed["effective_writable"] is False


def test_library_stats_after_scan(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()
    response = admin_client.post(
        "/api/v1/libraries",
        json={
            "name": "TV",
            "endpoint_id": source["id"],
            "root_path": str(root),
            "media_type": "tv",
            "exclusions": {"min_size_bytes": 0},
        },
    )
    assert response.status_code == 200, response.text
    library = response.json()["data"]

    show_file = root / "Show/Show.2023.S01E01.mkv"
    show_file.parent.mkdir()
    show_file.write_bytes(b"video")
    (root / "random_video.mp4").write_bytes(b"video")

    scan = admin_client.app.state.scan_service.scan_library(library["id"])
    assert scan.parsed == 1

    fetched = admin_client.get(f"/api/v1/libraries/{library['id']}").json()["data"]
    assert fetched["stats"] == {
        "series": 1,
        "episodes": 0,
        "unrecognized": 1,
        "review_pending": 1,
        "missing_files": 0,
    }


def test_library_stats_count_missing_files(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()
    response = admin_client.post(
        "/api/v1/libraries",
        json={
            "name": "TV",
            "endpoint_id": source["id"],
            "root_path": str(root),
            "media_type": "tv",
            "exclusions": {"min_size_bytes": 0},
        },
    )
    library = response.json()["data"]
    show_file = root / "Show/Show.2023.S01E01.mkv"
    show_file.parent.mkdir()
    show_file.write_bytes(b"video")
    admin_client.app.state.scan_service.scan_library(library["id"])

    with admin_client.app.state.database.write() as connection:
        connection.exec_driver_sql(
            "UPDATE media_files SET index_state = 'missing' WHERE library_id = ?",
            (library["id"],),
        )

    fetched = admin_client.get(f"/api/v1/libraries/{library['id']}").json()["data"]
    assert fetched["stats"]["missing_files"] == 1


def test_library_stats_count_episodes_after_scrape(
    admin_client: TestClient, media_root: Path
) -> None:
    from tests.api.test_plans import setup_ready_library

    library, _source_file, _series_id = setup_ready_library(admin_client, media_root)

    fetched = admin_client.get(f"/api/v1/libraries/{library['id']}").json()["data"]
    assert fetched["stats"]["series"] == 1
    assert fetched["stats"]["episodes"] == 1
    assert fetched["stats"]["review_pending"] == 1
    assert fetched["effective_writable"] is True
    assert fetched["read_only_reason"] is None


def test_library_execution_settings_default_and_resolved(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()

    library = create_library(admin_client, source["id"], root)

    assert library["execution_concurrency"] == 4
    assert library["write_options"] == {
        "nfo": True,
        "images": {
            "enabled": True,
            "poster": True,
            "fanart": True,
            "season_poster": True,
            "thumb": True,
        },
    }


def test_library_update_replaces_write_options(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()
    library = create_library(admin_client, source["id"], root)

    response = admin_client.patch(
        f"/api/v1/libraries/{library['id']}",
        json={
            "execution_concurrency": 8,
            "write_options": {"nfo": False, "images": {"poster": False}},
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["execution_concurrency"] == 8
    assert data["write_options"]["nfo"] is False
    assert data["write_options"]["images"]["poster"] is False
    assert data["write_options"]["images"]["fanart"] is True
    assert data["write_options"]["images"]["enabled"] is True


def test_library_rejects_out_of_range_execution_concurrency(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()

    for value in (0, 17):
        response = admin_client.post(
            "/api/v1/libraries",
            json={
                "name": "bad",
                "endpoint_id": source["id"],
                "root_path": str(root),
                "media_type": "tv",
                "execution_concurrency": value,
            },
        )
        assert response.status_code == 400, response.text
        assert response.json()["code"] == 40001
