from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.clock import now_ms
from app.errors import StorageError
from tests.api.test_plan_series_sidecars import FakeImageFetcher
from tests.api.test_strm_execute import create_strm_plan
from tests.api.test_strm_plans import seed_openlist_library
from tests.conftest import wait_for_task


def setup_executed(
    client: TestClient, tmp_path: Path
) -> tuple[dict, dict, dict, int, int]:
    library, source, mirror, _, media_file_id = seed_openlist_library(
        client, tmp_path
    )
    plan_id = create_strm_plan(
        client, library["id"], source["id"], mirror["id"], tmp_path
    )
    client.app.state.strm_execute_service._image_fetcher = FakeImageFetcher()
    client.post(f"/api/v1/plans/{plan_id}/confirm")
    task = client.post(f"/api/v1/plans/{plan_id}/execute").json()["data"]
    executed = wait_for_task(client, task["id"])
    assert executed["status"] == "succeeded", executed
    return library, source, mirror, media_file_id, plan_id


def execute_plan(client: TestClient, plan_id: int) -> dict:
    client.app.state.strm_execute_service._image_fetcher = FakeImageFetcher()
    client.post(f"/api/v1/plans/{plan_id}/confirm")
    task = client.post(f"/api/v1/plans/{plan_id}/execute").json()["data"]
    return wait_for_task(client, task["id"])


def test_undo_removes_created_artifacts(
    admin_client: TestClient, tmp_path: Path
) -> None:
    _, _, _, _, plan_id = setup_executed(admin_client, tmp_path)

    task = admin_client.post(f"/api/v1/plans/{plan_id}/undo").json()["data"]
    undone = wait_for_task(admin_client, task["id"])

    assert undone["status"] == "succeeded", undone
    root = tmp_path / "mirror-root/tv"
    assert not (root / "Show/Season 01/01.strm").exists()
    assert admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]["status"] == (
        "undone"
    )
    undo_plan = admin_client.get(
        f"/api/v1/plans/{undone['result']['plan_id']}"
    ).json()["data"]
    assert undo_plan["kind"] == "undo"
    assert undo_plan["undo_of_plan_id"] == plan_id


def test_undo_update_restores_previous_content(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, _ = setup_executed(admin_client, tmp_path)
    update_plan = create_strm_plan(
        admin_client,
        library["id"],
        source["id"],
        mirror["id"],
        tmp_path,
        base_url="http://nas:5244/new",
    )
    assert execute_plan(admin_client, update_plan)["status"] == "succeeded"
    strm = tmp_path / "mirror-root/tv/Show/Season 01/01.strm"
    assert strm.read_text(encoding="utf-8").startswith("http://nas:5244/new/")

    task = admin_client.post(f"/api/v1/plans/{update_plan}/undo").json()["data"]
    undone = wait_for_task(admin_client, task["id"])

    assert undone["status"] == "succeeded", undone
    assert strm.read_text(encoding="utf-8") == (
        "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
    )


def test_undo_delete_recreates_artifacts(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, media_file_id, _ = setup_executed(
        admin_client, tmp_path
    )
    admin_client.app.state.media_file_repository.mark_missing(
        [media_file_id], now_ms()
    )
    delete_plan = create_strm_plan(
        admin_client, library["id"], source["id"], mirror["id"], tmp_path
    )
    assert execute_plan(admin_client, delete_plan)["status"] == "succeeded"
    root = tmp_path / "mirror-root/tv"
    assert not (root / "Show/Season 01/01.strm").exists()
    admin_client.app.state.strm_undo_service._image_fetcher = FakeImageFetcher()

    task = admin_client.post(f"/api/v1/plans/{delete_plan}/undo").json()["data"]
    undone = wait_for_task(admin_client, task["id"])

    assert undone["status"] == "succeeded", undone
    assert (root / "Show/Season 01/01.strm").read_text(encoding="utf-8") == (
        "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
    )
    assert (root / "Show/Season 01/01.nfo").exists()
    assert (root / "Show/poster.jpg").exists()


def test_undo_failure_restores_original_plan_status(
    admin_client: TestClient, tmp_path: Path, monkeypatch
) -> None:
    _, _, _, _, plan_id = setup_executed(admin_client, tmp_path)

    def boom(*args, **kwargs):
        raise StorageError("boom")

    monkeypatch.setattr(
        admin_client.app.state.strm_undo_service, "_undo_item", boom
    )
    task = admin_client.post(f"/api/v1/plans/{plan_id}/undo").json()["data"]
    undone = wait_for_task(admin_client, task["id"])

    assert undone["status"] == "failed"
    assert admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]["status"] == (
        "completed"
    )


def test_undo_skips_externally_modified_file(
    admin_client: TestClient, tmp_path: Path
) -> None:
    _, _, _, _, plan_id = setup_executed(admin_client, tmp_path)
    strm = tmp_path / "mirror-root/tv/Show/Season 01/01.strm"
    strm.write_bytes(b"user changed")

    task = admin_client.post(f"/api/v1/plans/{plan_id}/undo").json()["data"]
    undone = wait_for_task(admin_client, task["id"])

    assert undone["status"] == "partial", undone
    assert strm.read_bytes() == b"user changed"
    assert admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]["status"] == (
        "partially_undone"
    )
