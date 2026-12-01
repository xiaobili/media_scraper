from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from tests.api.test_plan_series_sidecars import ArtworkProvider
from tests.api.test_plans import (
    create_confirmed_plan,
    run_plan_task,
    setup_ready_library,
)

SAME_NAME = "Show - S01E01 - Pilot.mkv"


def test_same_name_episode_still_writes_episode_nfo(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(
        admin_client, media_root, source_name=SAME_NAME, lock_match=True
    )
    plan_id, plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    assert Path(plan["items"][0]["dst_path"]) == source_file

    executed = run_plan_task(admin_client, plan_id, "execute")

    assert executed["status"] == "succeeded"
    assert executed["result"]["succeeded"] == 1
    assert executed["result"]["skipped"] == 0
    assert source_file.exists()
    episode_nfo = source_file.with_suffix(".nfo")
    assert episode_nfo.exists()
    assert "Pilot" in episode_nfo.read_text(encoding="utf-8")
    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert detail["items"][0]["status"] == "succeeded"


def test_same_name_episode_with_existing_nfo_is_skipped(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(
        admin_client, media_root, source_name=SAME_NAME, lock_match=True
    )
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    episode_nfo = source_file.with_suffix(".nfo")
    episode_nfo.write_bytes(b"existing")

    executed = run_plan_task(admin_client, plan_id, "execute")

    assert executed["result"]["skipped"] == 1
    assert executed["result"]["succeeded"] == 0
    assert episode_nfo.read_bytes() == b"existing"
    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert detail["items"][0]["status"] == "skipped"


def test_same_name_episode_with_drifted_source_is_skipped(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(
        admin_client, media_root, source_name=SAME_NAME, lock_match=True
    )
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    source_file.write_bytes(b"changed video")

    executed = run_plan_task(admin_client, plan_id, "execute")

    assert executed["result"]["skipped"] == 1
    assert not source_file.with_suffix(".nfo").exists()
    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert detail["items"][0]["status"] == "skipped"


def test_same_name_episode_sidecars_can_be_undone(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(
        admin_client, media_root, source_name=SAME_NAME, lock_match=True
    )
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    episode_nfo = source_file.with_suffix(".nfo")
    run_plan_task(admin_client, plan_id, "execute")
    assert episode_nfo.exists()

    undone = run_plan_task(admin_client, plan_id, "undo")

    assert undone["result"]["status"] == "completed"
    assert source_file.exists()
    assert not episode_nfo.exists()
    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert detail["status"] == "undone"


def test_case_only_different_target_is_a_conflict(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(
        admin_client,
        media_root,
        source_name="show - S01E01 - Pilot.mkv",
        lock_match=True,
    )
    plan_id, plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    target = Path(plan["items"][0]["dst_path"])
    assert target != source_file
    target.write_bytes(b"other")

    executed = run_plan_task(admin_client, plan_id, "execute")

    assert executed["result"]["skipped"] == 1
    assert source_file.read_bytes() == b"video"
    assert target.read_bytes() == b"other"
    assert not target.with_suffix(".nfo").exists()
    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    item = detail["items"][0]
    assert item["status"] == "skipped"
    assert item["error_message"] == "目标已存在"


def test_same_name_multi_episode_writes_all_nfo_blocks(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(
        admin_client,
        media_root,
        source_name="Show - S01E01-E02 - Pilot.mkv",
        lock_match=True,
    )
    plan_id, plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    assert Path(plan["items"][0]["dst_path"]) == source_file

    executed = run_plan_task(admin_client, plan_id, "execute")

    assert executed["status"] == "succeeded"
    content = source_file.with_suffix(".nfo").read_text(encoding="utf-8")
    assert content.count("<episodedetails>") == 2
    assert "第2集" in content


class FailingImageFetcher:
    def fetch(self, url: str) -> Path:
        raise RuntimeError("boom")


def test_same_name_episode_artifact_failure_marks_item_failed(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(
        admin_client,
        media_root,
        source_name=SAME_NAME,
        lock_match=True,
        provider=ArtworkProvider(),
    )
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    admin_client.app.state.execute_service._image_fetcher = FailingImageFetcher()

    executed = run_plan_task(admin_client, plan_id, "execute")

    assert executed["status"] == "failed"
    assert executed["result"]["failed"] == 1
    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    item = detail["items"][0]
    assert item["status"] == "failed"
    assert item["error_message"] == "单集级产物写入失败"
    assert source_file.with_suffix(".nfo").exists()
    assert not source_file.with_name(f"{source_file.stem}-thumb.jpg").exists()
