from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.domain.values.media_type import MediaType
from app.domain.values.metadata import (
    Candidate,
    EpisodeMetadata,
    SeasonMetadata,
    SeriesMetadata,
)
from tests.api.test_sources import create_local_source
from tests.conftest import wait_for_task


class PlanFakeProvider:
    key = "tmdb"

    def search(
        self, query: str, media_type: MediaType, year: int | None, language: str
    ) -> list[Candidate]:
        return [
            Candidate(
                provider="tmdb",
                subject_id="1396",
                media_type=media_type,
                title="Show",
                original_title="Show",
                year=2008,
                total_episodes=1,
            )
        ]

    def get_series(self, subject_id: str, language: str) -> SeriesMetadata:
        return SeriesMetadata(
            provider="tmdb",
            subject_id=subject_id,
            media_type=MediaType.TV,
            title="Show",
            original_title="Show",
            overview="简介",
            premiered_date="2008-01-20",
            status="Ended",
            rating=9.0,
            votes=10,
            genres=("Drama",),
            studios=("AMC",),
            external_ids={"tmdb": subject_id},
            total_seasons=1,
            total_episodes=1,
            seasons=(
                SeasonMetadata(
                    season_number=1,
                    name="Season 1",
                    episodes=(
                        EpisodeMetadata(
                            season_number=1,
                            episode_number=1,
                            title="Pilot",
                            air_date="2008-01-20",
                            runtime_minutes=58,
                        ),
                    ),
                ),
            ),
        )


def setup_ready_library(
    client: TestClient,
    media_root: Path,
    *,
    writable: bool = True,
    source_name: str = "Show.2008.S01E01.mkv",
    lock_match: bool = False,
    provider: object | None = None,
) -> tuple[dict, Path, int]:
    source = create_local_source(client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
    if writable:
        preflight = client.post(
            f"/api/v1/sources/{source['id']}/preflight",
            json={"root_path": str(library_root)},
        )
        assert preflight.status_code == 200, preflight.text
        assert preflight.json()["data"]["writable"] is True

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
    source_file = library_root / "Show/Season 01" / source_name
    source_file.parent.mkdir(parents=True)
    source_file.write_bytes(b"video")
    scan = client.app.state.scan_service.scan_library(library["id"])
    assert scan.parsed == 1

    client.app.state.provider_registry.register(
        provider if provider is not None else PlanFakeProvider()
    )
    if lock_match:
        unlisted = client.get(f"/api/v1/libraries/{library['id']}/series")
        series_id = unlisted.json()["data"]["items"][0]["id"]
        locked = client.patch(
            f"/api/v1/series/{series_id}/match",
            json={"provider": "tmdb", "subject_id": "1396", "lock": True},
        )
        assert locked.status_code == 200, locked.text
    matched = client.post(f"/api/v1/libraries/{library['id']}/match")
    assert matched.status_code == 200, matched.text
    wait_for_task(client, matched.json()["data"]["id"])
    series = client.get(f"/api/v1/libraries/{library['id']}/series").json()["data"]["items"][0]
    scraped = client.post(f"/api/v1/series/{series['id']}/scrape", json={})
    assert scraped.status_code == 200, scraped.text
    wait_for_task(client, scraped.json()["data"]["id"])
    return library, source_file, int(series["id"])


def create_confirmed_plan(
    client: TestClient, library_id: int, mode: str
) -> tuple[int, dict]:
    created = client.post(
        f"/api/v1/libraries/{library_id}/plans",
        json={"mode": mode},
    )
    assert created.status_code == 200, created.text
    task = wait_for_task(client, created.json()["data"]["id"])
    assert task["status"] == "succeeded", task
    plan_id = task["result"]["plan_id"]
    plan = client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    confirmed = client.post(f"/api/v1/plans/{plan_id}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    return int(plan_id), plan


def run_plan_task(client: TestClient, plan_id: int, action: str) -> dict:
    response = client.post(f"/api/v1/plans/{plan_id}/{action}")
    assert response.status_code == 200, response.text
    return wait_for_task(client, response.json()["data"]["id"])


def test_archive_plan_execute_and_undo(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(admin_client, media_root)
    plan_id, plan = create_confirmed_plan(admin_client, library["id"], "archive")

    item = plan["items"][0]
    target = Path(item["dst_path"])
    assert plan["status"] == "draft"
    assert target == (
        media_root / "tv/Show (2008)/Season 01/Show - S01E01 - Pilot.mkv"
    )
    assert "series_nfo" not in item["sidecars"]
    assert item["sidecars"].get("images", []) == []
    assert item["sidecars"]["episode_nfo"]["dst"].endswith(
        "Show - S01E01 - Pilot.nfo"
    )
    series_sidecars = plan["series_sidecars"]
    assert [(sidecar["kind"], sidecar["dst"]) for sidecar in series_sidecars] == [
        ("series_nfo", str(media_root / "tv/Show (2008)/tvshow.nfo")),
    ]
    assert series_sidecars[0]["status"] == "pending"
    assert series_sidecars[0]["series_title"] == "Show"

    executed = run_plan_task(admin_client, plan_id, "execute")
    assert executed["status"] == "succeeded"
    assert executed["result"] == {
        "plan_id": plan_id,
        "status": "completed",
        "succeeded": 1,
        "skipped": 0,
        "failed": 0,
    }
    assert not source_file.exists()
    assert target.exists()
    series_nfo = media_root / "tv/Show (2008)/tvshow.nfo"
    episode_nfo = target.with_suffix(".nfo")
    assert series_nfo.exists()
    assert episode_nfo.exists()
    assert "Show" in series_nfo.read_text(encoding="utf-8")
    assert "Pilot" in episode_nfo.read_text(encoding="utf-8")

    undone = run_plan_task(admin_client, plan_id, "undo")
    assert undone["status"] == "succeeded"
    assert undone["result"]["status"] == "completed"
    assert source_file.exists()
    assert not target.exists()
    assert not series_nfo.exists()
    assert not episode_nfo.exists()
    original = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert original["status"] == "undone"


def test_in_place_rename_and_undo(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(admin_client, media_root)
    plan_id, plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )
    target = Path(plan["items"][0]["dst_path"])
    assert target == (
        media_root / "tv/Show/Season 01/Show - S01E01 - Pilot.mkv"
    )
    assert [sidecar["kind"] for sidecar in plan["series_sidecars"]] == ["series_nfo"]

    executed = run_plan_task(admin_client, plan_id, "execute")
    assert executed["status"] == "succeeded"
    assert not source_file.exists()
    assert target.exists()
    assert target.with_suffix(".nfo").exists()

    undone = run_plan_task(admin_client, plan_id, "undo")
    assert undone["status"] == "succeeded"
    assert source_file.exists()
    assert not target.exists()


def test_plan_task_only_includes_requested_series_ids(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _source_file, series_id = setup_ready_library(admin_client, media_root)
    other_file = media_root / "tv/Other/Season 01/Other.2008.S01E01.mkv"
    other_file.parent.mkdir(parents=True)
    other_file.write_bytes(b"other video")
    scan = admin_client.app.state.scan_service.scan_library(library["id"])
    assert scan.parsed == 1

    series_items = admin_client.get(
        f"/api/v1/libraries/{library['id']}/series"
    ).json()["data"]["items"]
    other_series = next(item for item in series_items if item["id"] != series_id)
    other_series_id = int(other_series["id"])
    locked = admin_client.patch(
        f"/api/v1/series/{other_series_id}/match",
        json={"provider": "tmdb", "subject_id": "1396", "lock": True},
    )
    assert locked.status_code == 200, locked.text
    scraped = admin_client.post(f"/api/v1/series/{other_series_id}/scrape", json={})
    assert scraped.status_code == 200, scraped.text
    assert wait_for_task(admin_client, scraped.json()["data"]["id"])["status"] == "succeeded"

    created = admin_client.post(
        f"/api/v1/libraries/{library['id']}/plans",
        json={"mode": "rename_in_place", "series_ids": [series_id]},
    )
    assert created.status_code == 200, created.text
    task = wait_for_task(admin_client, created.json()["data"]["id"])

    assert task["status"] == "succeeded", task
    assert task["params"]["series_ids"] == [series_id]
    plan = admin_client.get(
        f"/api/v1/plans/{task['result']['plan_id']}"
    ).json()["data"]
    assert {item["series_id"] for item in plan["items"]} == {series_id}


def test_conflict_skips_without_overwriting(
    admin_client: TestClient, media_root: Path
) -> None:
    library, source_file, _series_id = setup_ready_library(admin_client, media_root)
    plan_id, plan = create_confirmed_plan(admin_client, library["id"], "archive")
    target = Path(plan["items"][0]["dst_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"existing")

    executed = run_plan_task(admin_client, plan_id, "execute")
    assert executed["result"]["skipped"] == 1
    assert executed["result"]["failed"] == 0
    assert source_file.exists()
    assert target.read_bytes() == b"existing"
    assert not target.with_suffix(".nfo").exists()


def test_read_only_library_can_preview_but_not_execute(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _source_file, _series_id = setup_ready_library(
        admin_client, media_root, writable=False
    )
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    response = admin_client.post(f"/api/v1/plans/{plan_id}/execute")
    assert response.status_code == 200, response.text
    executed = wait_for_task(admin_client, response.json()["data"]["id"])

    assert executed["status"] == "failed"
    assert "只读" in (executed["error_message"] or "")


def test_plan_mutations_require_csrf(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _source_file, _series_id = setup_ready_library(admin_client, media_root)
    del admin_client.headers["X-CSRF-Token"]

    response = admin_client.post(
        f"/api/v1/libraries/{library['id']}/plans",
        json={"mode": "archive"},
    )

    assert response.status_code == 403


def test_plan_task_reports_progress(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _source_file, _series_id = setup_ready_library(admin_client, media_root)

    created = admin_client.post(
        f"/api/v1/libraries/{library['id']}/plans",
        json={"mode": "rename_in_place"},
    )
    assert created.status_code == 200, created.text
    task = wait_for_task(admin_client, created.json()["data"]["id"])

    assert task["status"] == "succeeded"
    assert task["progress"] == 1.0
    assert task["counts"] == {"done": 1, "total": 1}
