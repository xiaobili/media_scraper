from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.adapters.storage.local import LocalStorage
from app.adapters.storage.openlist import OpenListStorage
from app.clock import now_ms
from tests.api.test_plans import (
    create_confirmed_plan,
    run_plan_task,
    setup_ready_library,
)
from tests.api.test_sources import create_local_source
from tests.conftest import wait_for_task


@respx.mock
def test_openlist_missing_envelope_is_not_found() -> None:
    respx.post("http://nas:5244/api/fs/get").mock(
        return_value=httpx.Response(
            200,
            json={"code": 500, "message": "object not found", "data": None},
        )
    )
    storage = OpenListStorage(
        base_url="http://nas:5244", token="jwt", client=httpx.Client()
    )

    assert storage.exists("/missing") is False


def test_local_rename_never_overwrites(tmp_path: Path) -> None:
    storage = LocalStorage(str(tmp_path))
    source = tmp_path / "source.mkv"
    target = tmp_path / "target.mkv"
    source.write_bytes(b"source")
    target.write_bytes(b"target")

    with pytest.raises(FileExistsError):
        storage.rename(str(source), str(target), overwrite=False)

    assert source.read_bytes() == b"source"
    assert target.read_bytes() == b"target"


def test_undo_does_not_remove_non_empty_created_directory(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(admin_client, media_root)
    plan_id, plan = create_confirmed_plan(admin_client, library["id"], "archive")
    target = Path(plan["items"][0]["dst_path"])
    executed = run_plan_task(admin_client, plan_id, "execute")
    assert executed["status"] == "succeeded"
    extra = target.parent / "user-added-subtitle.ass"
    extra.write_text("subtitle", encoding="utf-8")

    undone = run_plan_task(admin_client, plan_id, "undo")

    assert undone["status"] == "succeeded"
    assert extra.exists()
    assert source_file.exists()
    assert not target.exists()


def test_plan_cannot_be_executed_twice(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _source_file, _series_id = setup_ready_library(admin_client, media_root)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    first = admin_client.post(f"/api/v1/plans/{plan_id}/execute")
    assert first.status_code == 200, first.text
    wait_for_task(admin_client, first.json()["data"]["id"])

    second = admin_client.post(f"/api/v1/plans/{plan_id}/execute")

    assert second.status_code == 409
    assert second.json()["code"] == 40901


def test_different_titles_in_one_folder_share_a_series(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
    response = admin_client.post(
        "/api/v1/libraries",
        json={
            "name": "TV",
            "endpoint_id": source["id"],
            "root_path": str(library_root),
            "media_type": "tv",
            "exclusions": {"min_size_bytes": 0},
        },
    )
    library = response.json()["data"]
    folder = library_root / "Show/Season 01"
    folder.mkdir(parents=True)
    (folder / "Other.S01E01.mkv").write_bytes(b"a")
    (folder / "Show.S01E02.mkv").write_bytes(b"b")

    admin_client.app.state.scan_service.scan_library(library["id"])

    with admin_client.app.state.database.read() as connection:
        rows = connection.exec_driver_sql(
            "SELECT parsed_title, count(*) FROM series WHERE library_id = ? "
            "GROUP BY parsed_title",
            (library["id"],),
        ).all()
    assert rows == [("Show", 1)]


def test_subdirectory_scan_marks_missing_under_prefix(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
    response = admin_client.post(
        "/api/v1/libraries",
        json={
            "name": "TV",
            "endpoint_id": source["id"],
            "root_path": str(library_root),
            "media_type": "tv",
            "exclusions": {"min_size_bytes": 0},
        },
    )
    library = response.json()["data"]
    show = library_root / "Show/Season 01/Show.S01E01.mkv"
    other = library_root / "Other/Season 01/Other.S01E01.mkv"
    show.parent.mkdir(parents=True)
    other.parent.mkdir(parents=True)
    show.write_bytes(b"a")
    other.write_bytes(b"b")
    admin_client.app.state.scan_service.scan_library(library["id"])
    other.unlink()

    result = admin_client.app.state.scan_service.scan_library(
        library["id"], sub_path="Other"
    )

    assert result.missing == 1
    with admin_client.app.state.database.read() as connection:
        state = connection.exec_driver_sql(
            "SELECT index_state FROM media_files WHERE name = 'Other.S01E01.mkv'"
        ).scalar_one()
    assert state == "missing"


def test_running_task_is_recovered_as_interrupted(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
    library = admin_client.post(
        "/api/v1/libraries",
        json={
            "name": "TV",
            "endpoint_id": source["id"],
            "root_path": str(library_root),
            "media_type": "tv",
        },
    ).json()["data"]
    repository = admin_client.app.state.task_repository
    now = now_ms()
    with admin_client.app.state.database.write() as connection:
        task_id = connection.exec_driver_sql(
            "INSERT INTO tasks "
            "(type, library_id, status, progress, counts_json, params_json, "
            "lease_owner, lease_expires_at_ms, created_at_ms, updated_at_ms) "
            "VALUES ('scan', ?, 'running', 0, '{}', '{}', 'dead', ?, ?, ?) "
            "RETURNING id",
            (library["id"], now + 60_000, now, now),
        ).scalar_one()

    recovered = repository.recover_interrupted(now_ms())

    assert recovered == 1
    assert repository.get(int(task_id)).status == "interrupted"
