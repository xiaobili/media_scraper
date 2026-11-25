from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from tests.api.test_plans import setup_ready_library
from tests.conftest import wait_for_task


def test_series_files_lists_media_files(
    admin_client: TestClient, media_root: Path
) -> None:
    _library, source_file, series_id = setup_ready_library(admin_client, media_root)

    response = admin_client.get(f"/api/v1/series/{series_id}/files")

    assert response.status_code == 200, response.text
    files = response.json()["data"]
    assert len(files) == 1
    assert files[0]["path"] == str(source_file)
    assert files[0]["series_id"] == series_id
    assert files[0]["parse_state"] == "parsed"
    assert files[0]["index_state"] == "active"
    assert files[0]["size_bytes"] == 5


def test_series_files_unknown_series(admin_client: TestClient) -> None:
    response = admin_client.get("/api/v1/series/9999/files")

    assert response.status_code == 404
    assert response.json()["code"] == 40401


def test_ignore_and_unignore_series(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _source_file, series_id = setup_ready_library(admin_client, media_root)

    ignored = admin_client.post(f"/api/v1/series/{series_id}/ignore")
    assert ignored.status_code == 200, ignored.text
    assert ignored.json()["data"]["match_state"] == "ignored"

    plan = admin_client.post(
        f"/api/v1/libraries/{library['id']}/plans",
        json={"mode": "rename_in_place"},
    )
    assert plan.status_code == 200, plan.text
    task = wait_for_task(admin_client, plan.json()["data"]["id"])
    assert task["status"] == "failed"
    assert "没有可执行" in (task["error_message"] or "")

    unignored = admin_client.delete(f"/api/v1/series/{series_id}/ignore")
    assert unignored.status_code == 200, unignored.text
    assert unignored.json()["data"]["match_state"] == "matched"


def test_unignore_without_provider_restores_unmatched(
    admin_client: TestClient, media_root: Path
) -> None:
    _library, _source_file, series_id = setup_ready_library(admin_client, media_root)
    cleared = admin_client.delete(f"/api/v1/series/{series_id}/match")
    assert cleared.status_code == 200, cleared.text

    ignored = admin_client.post(f"/api/v1/series/{series_id}/ignore")
    assert ignored.status_code == 200, ignored.text
    unignored = admin_client.delete(f"/api/v1/series/{series_id}/ignore")

    assert unignored.status_code == 200, unignored.text
    assert unignored.json()["data"]["match_state"] == "unmatched"


def test_ignore_locked_series_conflicts(
    admin_client: TestClient, media_root: Path
) -> None:
    _library, _source_file, series_id = setup_ready_library(admin_client, media_root)
    locked = admin_client.patch(
        f"/api/v1/series/{series_id}/match",
        json={"provider": "tmdb", "subject_id": "1396", "lock": True},
    )
    assert locked.status_code == 200, locked.text
    assert locked.json()["data"]["match_state"] == "locked"

    response = admin_client.post(f"/api/v1/series/{series_id}/ignore")

    assert response.status_code == 409
    assert response.json()["code"] == 40901


def test_ignore_requires_csrf(
    admin_client: TestClient, media_root: Path
) -> None:
    _library, _source_file, series_id = setup_ready_library(admin_client, media_root)
    admin_client.headers.pop("X-CSRF-Token", None)

    response = admin_client.post(f"/api/v1/series/{series_id}/ignore")

    assert response.status_code == 403
    assert response.json()["code"] == 40301
