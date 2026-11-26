from __future__ import annotations

import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.adapters.storage.local import LocalStorage
from tests.api.test_plan_gaps import setup_two_file_library
from tests.api.test_plans import create_confirmed_plan
from tests.conftest import wait_for_task


def set_concurrency(client: TestClient, library_id: int, value: int) -> None:
    response = client.patch(
        f"/api/v1/libraries/{library_id}",
        json={"execution_concurrency": value},
    )
    assert response.status_code == 200, response.text


def test_concurrency_one_runs_items_sequentially(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 1)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    original = service._execute_item
    lock = threading.Lock()
    active = 0
    max_active = 0

    def wrapped(*args, **kwargs):
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
        time.sleep(0.05)
        try:
            return original(*args, **kwargs)
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(service, "_execute_item", wrapped)
    summary = service.execute(plan_id)

    assert summary.status == "completed"
    assert summary.succeeded == 2
    assert max_active == 1


def test_concurrency_two_overlaps_items(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    original = service._execute_item
    lock = threading.Lock()
    active = 0
    max_active = 0

    def wrapped(*args, **kwargs):
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
        time.sleep(0.05)
        try:
            return original(*args, **kwargs)
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(service, "_execute_item", wrapped)
    summary = service.execute(plan_id)

    assert summary.status == "completed"
    assert summary.succeeded == 2
    assert max_active == 2


def test_series_sidecars_run_after_all_series_items(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    original_item = service._execute_item
    original_sidecar = service._execute_series_sidecar
    lock = threading.Lock()
    completed_items: list[int] = []
    sidecar_snapshots: list[int] = []

    def item_wrapper(*args, **kwargs):
        result = original_item(*args, **kwargs)
        with lock:
            completed_items.append(args[1].id)
        return result

    def sidecar_wrapper(*args, **kwargs):
        with lock:
            sidecar_snapshots.append(len(completed_items))
        return original_sidecar(*args, **kwargs)

    monkeypatch.setattr(service, "_execute_item", item_wrapper)
    monkeypatch.setattr(service, "_execute_series_sidecar", sidecar_wrapper)
    summary = service.execute(plan_id)

    assert summary.status == "completed"
    assert sidecar_snapshots == [2]


def test_cancel_stops_scheduling_new_items(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 1)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    calls = {"count": 0}

    def should_cancel() -> bool:
        calls["count"] += 1
        return calls["count"] > 1

    summary = service.execute(plan_id, should_cancel=should_cancel)

    assert summary.status == "canceled"
    assert summary.succeeded == 1
    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert detail["status"] == "canceled"
    assert [item["status"] for item in detail["items"]].count("pending") == 1


def test_item_failure_does_not_stop_other_items(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    original = service._execute_item
    failing_id = plan["items"][0]["id"]

    def wrapped(*args, **kwargs):
        if args[1].id == failing_id:
            return "failed", "boom"
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "_execute_item", wrapped)
    summary = service.execute(plan_id)

    assert summary.status == "partial"
    assert summary.failed == 1
    assert summary.succeeded == 1


def test_concurrent_directory_creation_is_serialized(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "archive"
    )

    calls: list[str] = []
    lock = threading.Lock()
    original = LocalStorage.mkdir

    def counting_mkdir(self, path: str, exist_ok: bool = False) -> bool:
        with lock:
            calls.append(path)
        time.sleep(0.02)
        return original(self, path, exist_ok)

    monkeypatch.setattr(LocalStorage, "mkdir", counting_mkdir)
    summary = admin_client.app.state.execute_service.execute(plan_id)

    assert summary.status == "completed"
    counts: dict[str, int] = {}
    for path in calls:
        counts[path] = counts.get(path, 0) + 1
    assert counts
    assert all(count == 1 for count in counts.values())


def test_storage_error_isolates_to_one_item(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    failing_src = plan["items"][0]["src_path"]
    original = LocalStorage.stat

    def flaky_stat(self, path: str):
        if path == failing_src:
            raise OSError("boom")
        return original(self, path)

    monkeypatch.setattr(LocalStorage, "stat", flaky_stat)
    summary = admin_client.app.state.execute_service.execute(plan_id)

    assert summary.status == "partial"
    assert summary.failed == 1
    assert summary.succeeded == 1
    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    by_src = {item["src_path"]: item["status"] for item in detail["items"]}
    assert by_src[failing_src] == "failed"


def test_retry_failed_retries_pending_items(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    service = admin_client.app.state.execute_service
    failing_id = plan["items"][0]["id"]

    def first_pass(*args, **kwargs):
        if args[1].id == failing_id:
            return "failed", "boom"
        return "skipped", "not now"

    monkeypatch.setattr(service, "_execute_item", first_pass)
    first = service.execute(plan_id)
    assert first.status == "failed"

    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    pending_id = next(
        item["id"] for item in detail["items"] if item["status"] == "skipped"
    )
    with admin_client.app.state.database.write() as connection:
        connection.exec_driver_sql(
            "UPDATE plan_items SET status = 'pending' WHERE id = ?", (pending_id,)
        )

    attempts: list[int] = []

    def second_pass(*args, **kwargs):
        attempts.append(args[1].id)
        return "succeeded", None

    monkeypatch.setattr(service, "_execute_item", second_pass)
    retried = admin_client.post(f"/api/v1/plans/{plan_id}/retry-failed")
    assert retried.status_code == 200, retried.text
    task = wait_for_task(admin_client, retried.json()["data"]["id"])

    assert task["status"] == "succeeded"
    assert pending_id in attempts
