from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from tests.api.test_plans import PlanFakeProvider
from tests.api.test_sources import create_local_source
from tests.conftest import wait_for_task


def setup_two_file_library(
    client: TestClient, media_root: Path
) -> tuple[dict, dict]:
    source = create_local_source(client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
    preflight = client.post(
        f"/api/v1/sources/{source['id']}/preflight",
        json={"root_path": str(library_root)},
    )
    assert preflight.status_code == 200, preflight.text
    response = client.post(
        "/api/v1/libraries",
        json={
            "name": "TV",
            "endpoint_id": source["id"],
            "root_path": str(library_root),
            "media_type": "tv",
            "exclusions": {"min_size_bytes": 0},
        },
    )
    assert response.status_code == 200, response.text
    library = response.json()["data"]
    for episode in (1, 2):
        source_file = (
            library_root / f"Show/Season 01/Show.2008.S01E{episode:02d}.mkv"
        )
        source_file.parent.mkdir(parents=True, exist_ok=True)
        source_file.write_bytes(b"video")
    scan = client.app.state.scan_service.scan_library(library["id"])
    assert scan.parsed == 2
    client.app.state.provider_registry.register(PlanFakeProvider())
    matched = client.post(f"/api/v1/libraries/{library['id']}/match")
    assert matched.status_code == 200, matched.text
    wait_for_task(client, matched.json()["data"]["id"])
    series = client.get(
        f"/api/v1/libraries/{library['id']}/series"
    ).json()["data"]["items"][0]
    return library, series


def create_plan(client: TestClient, library_id: int, mode: str) -> dict:
    response = client.post(
        f"/api/v1/libraries/{library_id}/plans",
        json={"mode": mode},
    )
    assert response.status_code == 200, response.text
    task = wait_for_task(client, response.json()["data"]["id"])
    assert task["status"] == "succeeded", task
    plan_id = task["result"]["plan_id"]
    plan = client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert plan["status"] == "draft"
    return plan


def test_global_plan_list_and_filters(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    first = create_plan(admin_client, library["id"], "rename_in_place")
    second = create_plan(admin_client, library["id"], "archive")

    listed = admin_client.get("/api/v1/plans")
    assert listed.status_code == 200, listed.text
    body = listed.json()["data"]
    assert body["total"] == 2
    assert [item["id"] for item in body["items"]] == [second["id"], first["id"]]
    assert all("items" not in item for item in body["items"])

    by_library = admin_client.get(
        "/api/v1/plans", params={"library_id": library["id"]}
    ).json()["data"]
    assert by_library["total"] == 2

    by_status = admin_client.get(
        "/api/v1/plans", params={"status": "draft"}
    ).json()["data"]
    assert by_status["total"] == 2

    paged = admin_client.get(
        "/api/v1/plans", params={"page_size": 1, "page": 1}
    ).json()["data"]
    assert paged["total"] == 2
    assert len(paged["items"]) == 1
    assert paged["items"][0]["id"] == second["id"]


def test_plan_items_include_series_info(
    admin_client: TestClient, media_root: Path
) -> None:
    library, series = setup_two_file_library(admin_client, media_root)
    plan = create_plan(admin_client, library["id"], "rename_in_place")

    assert len(plan["items"]) == 2
    for item in plan["items"]:
        assert item["series_id"] == series["id"]
        assert item["series_title"] == "Show"


def test_retry_failed_only_retries_failed_items(
    admin_client: TestClient,
    media_root: Path,
    monkeypatch,
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    plan = create_plan(admin_client, library["id"], "rename_in_place")
    confirmed = admin_client.post(f"/api/v1/plans/{plan['id']}/confirm")
    assert confirmed.status_code == 200, confirmed.text

    item_ids = [item["id"] for item in plan["items"]]
    skipped_id, failed_id = item_ids[0], item_ids[1]
    attempts: list[int] = []

    def partial_execute(plan_obj, item, lib, storage, cache, _dir_lock):
        attempts.append(item.id)
        if item.id == failed_id:
            return "failed", "boom"
        return "skipped", "not now"

    monkeypatch.setattr(
        admin_client.app.state.execute_service,
        "_execute_item",
        partial_execute,
    )
    executed = admin_client.post(f"/api/v1/plans/{plan['id']}/execute")
    assert executed.status_code == 200, executed.text
    first_task = wait_for_task(admin_client, executed.json()["data"]["id"])
    assert first_task["status"] == "failed"
    after_first = admin_client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    assert after_first["status"] == "failed"
    assert {item["status"] for item in after_first["items"]} == {
        "skipped",
        "failed",
    }

    attempts.clear()

    def successful_execute(plan_obj, item, lib, storage, cache, _dir_lock):
        attempts.append(item.id)
        return "succeeded", None

    monkeypatch.setattr(
        admin_client.app.state.execute_service,
        "_execute_item",
        successful_execute,
    )
    retried = admin_client.post(f"/api/v1/plans/{plan['id']}/retry-failed")
    assert retried.status_code == 200, retried.text
    retry_task = wait_for_task(admin_client, retried.json()["data"]["id"])
    assert retry_task["status"] == "succeeded", retry_task

    final = admin_client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    assert final["status"] == "completed"
    assert attempts == [failed_id]
    by_id = {item["id"]: item["status"] for item in final["items"]}
    assert by_id[skipped_id] == "skipped"
    assert by_id[failed_id] == "succeeded"


def test_retry_failed_rejects_draft_plan(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    plan = create_plan(admin_client, library["id"], "rename_in_place")

    response = admin_client.post(f"/api/v1/plans/{plan['id']}/retry-failed")

    assert response.status_code == 409
    assert response.json()["code"] == 40901
