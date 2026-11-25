from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from tests.api.test_sources import create_local_source
from tests.conftest import wait_for_task


def test_scan_task_runs_in_background(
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
    assert response.status_code == 200, response.text
    library = response.json()["data"]
    source_file = library_root / "Show/Season 01/Show.S01E01.mkv"
    source_file.parent.mkdir(parents=True)
    source_file.write_bytes(b"video")

    created = admin_client.post(
        f"/api/v1/libraries/{library['id']}/scan",
        json={},
    )
    assert created.status_code == 200, created.text
    task_id = created.json()["data"]["id"]

    deadline = time.monotonic() + 5.0
    task = created.json()["data"]
    while time.monotonic() < deadline:
        fetched = admin_client.get(f"/api/v1/tasks/{task_id}")
        assert fetched.status_code == 200, fetched.text
        task = fetched.json()["data"]
        if task["status"] in {"succeeded", "failed", "canceled"}:
            break
        time.sleep(0.05)

    assert task["status"] == "succeeded", task
    assert task["result"]["parsed"] == 1
    assert task["counts"]["done"] >= 1

    with admin_client.app.state.database.read() as connection:
        count = connection.exec_driver_sql(
            "SELECT count(*) FROM media_files WHERE library_id = ?",
            (library["id"],),
        ).scalar_one()
    assert count == 1

    listed = admin_client.get(
        "/api/v1/tasks", params={"library_id": library["id"]}
    )
    assert listed.status_code == 200
    assert listed.json()["data"]["items"][0]["id"] == task_id

    logs = admin_client.get(f"/api/v1/tasks/{task_id}/logs")
    assert logs.status_code == 200, logs.text
    entries = logs.json()["data"]
    assert len(entries) >= 2
    messages = [entry["message"] for entry in entries]
    assert any("任务开始" in message for message in messages)
    assert any("任务结束" in message for message in messages)
    assert {entry["level"] for entry in entries} <= {"info", "warning", "error"}
    assert [entry["id"] for entry in entries] == sorted(
        entry["id"] for entry in entries
    )

    after_first = admin_client.get(
        f"/api/v1/tasks/{task_id}/logs",
        params={"after_id": entries[0]["id"]},
    )
    assert after_first.status_code == 200
    assert [entry["id"] for entry in after_first.json()["data"]] == [
        entry["id"] for entry in entries[1:]
    ]


def test_task_logs_unknown_task(admin_client: TestClient) -> None:
    response = admin_client.get("/api/v1/tasks/9999/logs")

    assert response.status_code == 404
    assert response.json()["code"] == 40401


def test_task_logs_limit_is_bounded(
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
    created = admin_client.post(
        f"/api/v1/libraries/{library['id']}/scan", json={}
    )
    task_id = created.json()["data"]["id"]
    wait_for_task(admin_client, task_id)

    too_many = admin_client.get(
        f"/api/v1/tasks/{task_id}/logs", params={"limit": 501}
    )

    assert too_many.status_code == 400
    assert too_many.json()["code"] == 40001
