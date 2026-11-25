from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from tests.api.test_sources import create_local_source


def setup_library(client: TestClient, media_root: Path) -> tuple[dict, Path]:
    source = create_local_source(client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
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
    for name in ("Show.S01E01.mkv", "Show.S01E02.mkv"):
        path = library_root / "Show/Season 01" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
    return library, library_root


def test_incremental_scan_skips_unchanged_and_full_reparses(
    admin_client: TestClient, media_root: Path
) -> None:
    library, library_root = setup_library(admin_client, media_root)
    service = admin_client.app.state.scan_service

    first = service.scan_library(library["id"])
    second = service.scan_library(library["id"])

    assert first.parsed == 2
    assert second.indexed == 2
    assert second.parsed == 0
    assert second.unchanged == 2
    assert second.series_count == 1

    changed = library_root / "Show/Season 01/Show.S01E01.mkv"
    changed.write_bytes(b"changed-size")
    third = service.scan_library(library["id"])

    assert third.unchanged == 1
    assert third.parsed == 1

    full = service.scan_library(library["id"], full=True)

    assert full.unchanged == 0
    assert full.parsed == 2


def test_scan_progress_reports_total(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _library_root = setup_library(admin_client, media_root)
    updates: list[tuple[int, int]] = []

    admin_client.app.state.scan_service.scan_library(
        library["id"], progress=lambda done, total: updates.append((done, total))
    )

    assert updates[-1] == (2, 2)
    assert all(done <= total for done, total in updates)


def test_scan_api_accepts_path_and_full(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _library_root = setup_library(admin_client, media_root)

    response = admin_client.post(
        f"/api/v1/libraries/{library['id']}/scan",
        json={"path": "Show", "full": True},
    )

    assert response.status_code == 200, response.text
    task = response.json()["data"]
    assert task["params"] == {"path": "Show", "full": True}

    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        fetched = admin_client.get(f"/api/v1/tasks/{task['id']}").json()["data"]
        if fetched["status"] in {"succeeded", "failed", "canceled"}:
            break
        time.sleep(0.05)
    assert fetched["status"] == "succeeded", fetched
    assert fetched["result"]["parsed"] == 2
