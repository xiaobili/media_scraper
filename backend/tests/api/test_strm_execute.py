from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.clock import now_ms
from tests.api.test_plan_series_sidecars import FakeImageFetcher
from tests.api.test_strm_plans import seed_openlist_library
from tests.conftest import wait_for_task


def create_strm_plan(
    client: TestClient,
    library_id: int,
    source_id: int,
    mirror_id: int,
    tmp_path: Path,
    *,
    write_options: dict[str, bool] | None = None,
    base_url: str = "http://nas:5244",
) -> int:
    client.patch(
        f"/api/v1/sources/{source_id}",
        json={"strm_base_url": base_url},
    )
    body: dict[str, object] = {
        "mode": "local_mirror",
        "endpoint_id": mirror_id,
        "root_path": str(tmp_path / "mirror-root/tv"),
    }
    if write_options is not None:
        body["write_options"] = write_options
    client.put(f"/api/v1/libraries/{library_id}/strm", json=body)
    task = client.post(
        f"/api/v1/libraries/{library_id}/strm-plans", json={}
    ).json()["data"]
    finished = wait_for_task(client, task["id"])
    assert finished["status"] == "succeeded", finished
    return finished["result"]["plan_id"]


def execute_plan(client: TestClient, plan_id: int) -> dict:
    client.post(f"/api/v1/plans/{plan_id}/confirm")
    task = client.post(f"/api/v1/plans/{plan_id}/execute").json()["data"]
    return wait_for_task(client, task["id"])


def test_execute_writes_strm_and_optional_artifacts(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, _ = seed_openlist_library(admin_client, tmp_path)
    plan_id = create_strm_plan(
        admin_client, library["id"], source["id"], mirror["id"], tmp_path
    )
    fetcher = FakeImageFetcher()
    admin_client.app.state.strm_execute_service._image_fetcher = fetcher

    task = execute_plan(admin_client, plan_id)

    assert task["status"] == "succeeded", task
    root = tmp_path / "mirror-root/tv"
    strm = root / "Show/Season 01/01.strm"
    assert strm.read_text(encoding="utf-8") == (
        "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
    )
    assert strm.with_suffix(".nfo").exists()
    assert (root / "Show/poster.jpg").exists()
    assert (root / "Show/tvshow.nfo").exists()
    plan = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert plan["status"] == "completed"
    assert plan["items"][0]["status"] == "succeeded"
    assert fetcher.calls == ["https://img/p.jpg"]


def test_user_file_conflict_is_skipped(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, _ = seed_openlist_library(admin_client, tmp_path)
    plan_id = create_strm_plan(
        admin_client,
        library["id"],
        source["id"],
        mirror["id"],
        tmp_path,
        write_options={"nfo": False, "poster": False},
    )
    strm = tmp_path / "mirror-root/tv/Show/Season 01/01.strm"
    strm.parent.mkdir(parents=True)
    strm.write_bytes(b"user-owned")

    task = execute_plan(admin_client, plan_id)

    assert task["status"] == "succeeded", task
    assert strm.read_bytes() == b"user-owned"
    plan = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert plan["items"][0]["status"] == "skipped"


def test_second_plan_conflicts_when_registered_file_was_modified(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, _ = seed_openlist_library(admin_client, tmp_path)
    plan_id = create_strm_plan(
        admin_client, library["id"], source["id"], mirror["id"], tmp_path
    )
    fetcher = FakeImageFetcher()
    admin_client.app.state.strm_execute_service._image_fetcher = fetcher
    assert execute_plan(admin_client, plan_id)["status"] == "succeeded"

    strm = tmp_path / "mirror-root/tv/Show/Season 01/01.strm"
    strm.write_bytes(b"externally changed content")
    admin_client.patch(
        f"/api/v1/sources/{source['id']}",
        json={"strm_base_url": "http://nas:5244/other"},
    )
    task = admin_client.post(
        f"/api/v1/libraries/{library['id']}/strm-plans", json={}
    ).json()["data"]
    finished = wait_for_task(admin_client, task["id"])
    assert finished["status"] == "succeeded", finished
    conflict_plan = finished["result"]["plan_id"]
    detail = admin_client.get(f"/api/v1/plans/{conflict_plan}").json()["data"]
    changes = detail["items"][0]["sidecars"]["strm"]["changes"]
    assert any(change["change"] == "conflict" for change in changes)

    executed = execute_plan(admin_client, conflict_plan)

    assert executed["status"] == "succeeded", executed
    assert strm.read_bytes() == b"externally changed content"
    detail = admin_client.get(f"/api/v1/plans/{conflict_plan}").json()["data"]
    assert detail["items"][0]["status"] == "skipped"


def test_read_only_source_still_executes(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, _ = seed_openlist_library(admin_client, tmp_path)
    with admin_client.app.state.database.write() as connection:
        connection.exec_driver_sql(
            "UPDATE source_endpoints SET writable = 0, capabilities_json = '{}' "
            "WHERE id = ?",
            (source["id"],),
        )
    plan_id = create_strm_plan(
        admin_client, library["id"], source["id"], mirror["id"], tmp_path
    )
    admin_client.app.state.strm_execute_service._image_fetcher = FakeImageFetcher()

    task = execute_plan(admin_client, plan_id)

    assert task["status"] == "succeeded", task
    assert (tmp_path / "mirror-root/tv/Show/Season 01/01.strm").exists()


def test_read_only_destination_fails_execution(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, _ = seed_openlist_library(admin_client, tmp_path)
    plan_id = create_strm_plan(
        admin_client, library["id"], source["id"], mirror["id"], tmp_path
    )
    admin_client.post(f"/api/v1/plans/{plan_id}/confirm")
    with admin_client.app.state.database.write() as connection:
        connection.exec_driver_sql(
            "UPDATE source_endpoints SET writable = 0, capabilities_json = '{}' "
            "WHERE id = ?",
            (mirror["id"],),
        )

    task = admin_client.post(
        f"/api/v1/plans/{plan_id}/execute"
    ).json()["data"]
    finished = wait_for_task(admin_client, task["id"])

    assert finished["status"] == "failed"
    assert "只读" in (finished["error_message"] or "")


def test_disabling_poster_deletes_registered_poster(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, _ = seed_openlist_library(admin_client, tmp_path)
    first_plan = create_strm_plan(
        admin_client, library["id"], source["id"], mirror["id"], tmp_path
    )
    admin_client.app.state.strm_execute_service._image_fetcher = FakeImageFetcher()
    assert execute_plan(admin_client, first_plan)["status"] == "succeeded"
    poster = tmp_path / "mirror-root/tv/Show/poster.jpg"
    assert poster.exists()

    second_plan = create_strm_plan(
        admin_client,
        library["id"],
        source["id"],
        mirror["id"],
        tmp_path,
        write_options={"nfo": True, "poster": False},
    )
    executed = execute_plan(admin_client, second_plan)

    assert executed["status"] == "succeeded", executed
    assert not poster.exists()


def test_missing_source_deletes_artifacts_and_empty_dirs(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, media_file_id = seed_openlist_library(
        admin_client, tmp_path
    )
    first_plan = create_strm_plan(
        admin_client, library["id"], source["id"], mirror["id"], tmp_path
    )
    admin_client.app.state.strm_execute_service._image_fetcher = FakeImageFetcher()
    assert execute_plan(admin_client, first_plan)["status"] == "succeeded"
    root = tmp_path / "mirror-root/tv"
    assert (root / "Show/Season 01/01.strm").exists()

    admin_client.app.state.media_file_repository.mark_missing(
        [media_file_id], now_ms()
    )
    second_plan = create_strm_plan(
        admin_client, library["id"], source["id"], mirror["id"], tmp_path
    )
    executed = execute_plan(admin_client, second_plan)

    assert executed["status"] == "succeeded", executed
    assert not (root / "Show").exists()
    assert root.exists()


def test_cancel_marks_plan_canceled(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, _ = seed_openlist_library(admin_client, tmp_path)
    plan_id = create_strm_plan(
        admin_client, library["id"], source["id"], mirror["id"], tmp_path
    )
    admin_client.post(f"/api/v1/plans/{plan_id}/confirm")

    summary = admin_client.app.state.strm_execute_service.execute(
        plan_id, should_cancel=lambda: True
    )

    assert summary.status == "canceled"
    assert admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]["status"] == (
        "canceled"
    )
