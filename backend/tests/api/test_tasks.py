from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from tests.api.test_sources import create_local_source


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
    assert task["counts"]["scanned"] >= 1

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
