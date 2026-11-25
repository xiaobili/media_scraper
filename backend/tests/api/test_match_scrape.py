from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.domain.values.media_type import MediaType
from app.domain.values.metadata import (
    Actor,
    Candidate,
    EpisodeMetadata,
    SeasonMetadata,
    SeriesMetadata,
)
from tests.api.test_sources import create_local_source
from tests.conftest import wait_for_task


class FakeProvider:
    key = "tmdb"

    def __init__(self) -> None:
        self.search_calls = 0
        self.get_calls = 0

    def search(
        self,
        query: str,
        media_type: MediaType,
        year: int | None,
        language: str,
    ) -> list[Candidate]:
        self.search_calls += 1
        return [
            Candidate(
                provider="tmdb",
                subject_id="1396",
                media_type=media_type,
                title="Show",
                original_title="Show",
                year=2008,
                poster_url="https://image.tmdb.org/t/p/w500/poster.jpg",
                overview="简介",
                total_episodes=2,
                popularity=10.0,
                vote_average=9.0,
            )
        ]

    def get_series(self, subject_id: str, language: str) -> SeriesMetadata:
        self.get_calls += 1
        episodes = (
            EpisodeMetadata(
                season_number=1,
                episode_number=1,
                title="Pilot",
                air_date="2008-01-20",
                runtime_minutes=58,
                still_url="https://image.tmdb.org/t/p/w300/still1.jpg",
                rating=8.8,
            ),
            EpisodeMetadata(
                season_number=1,
                episode_number=2,
                title="Cat's in the Bag...",
                air_date="2008-01-27",
                runtime_minutes=48,
                rating=8.7,
            ),
        )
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
            votes=100,
            genres=("Drama",),
            studios=("AMC",),
            external_ids={"tmdb": subject_id, "imdb": "tt0000001"},
            poster_url="https://image.tmdb.org/t/p/w500/poster.jpg",
            fanart_url="https://image.tmdb.org/t/p/w1280/backdrop.jpg",
            total_seasons=1,
            total_episodes=2,
            actors=(Actor(name="Actor", role="Role", order=0),),
            seasons=(
                SeasonMetadata(
                    season_number=1,
                    name="Season 1",
                    poster_url="https://image.tmdb.org/t/p/w500/season.jpg",
                    episodes=episodes,
                ),
            ),
        )


def setup_library(client: TestClient, media_root: Path) -> tuple[dict, dict]:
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
    path = library_root / "Show/Season 01/Show.2008.S01E01.mkv"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"x")
    scan = client.app.state.scan_service.scan_library(library["id"])
    assert scan.parsed == 1
    return library, {"root": library_root, "file": path}


def series_rows(client: TestClient, series_id: int) -> tuple:
    with client.app.state.database.read() as connection:
        return connection.exec_driver_sql(
            "SELECT title, provider, provider_subject_id, match_state, rating "
            "FROM series WHERE id = ?",
            (series_id,),
        ).one()


def test_auto_match_lock_scrape_and_detail(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _paths = setup_library(admin_client, media_root)
    fake = FakeProvider()
    admin_client.app.state.provider_registry.register(fake)

    matched = admin_client.post(f"/api/v1/libraries/{library['id']}/match")
    assert matched.status_code == 200, matched.text
    match_task = wait_for_task(admin_client, matched.json()["data"]["id"])
    assert match_task["status"] == "succeeded"
    assert match_task["result"]["matched"] == 1
    assert fake.search_calls == 1

    listed = admin_client.get(
        f"/api/v1/libraries/{library['id']}/series", params={"state": "matched"}
    )
    assert listed.status_code == 200
    items = listed.json()["data"]["items"]
    assert len(items) == 1
    series_id = items[0]["id"]
    assert items[0]["confidence"] >= 0.85

    candidates = admin_client.get(f"/api/v1/series/{series_id}/candidates")
    assert candidates.status_code == 200
    assert candidates.json()["data"][0]["title"] == "Show"
    assert candidates.json()["data"][0]["confidence"] >= 0.85

    locked = admin_client.patch(
        f"/api/v1/series/{series_id}/match",
        json={"provider": "tmdb", "subject_id": "1396", "lock": True},
    )
    assert locked.status_code == 200
    assert locked.json()["data"]["locked"] is True

    scraped = admin_client.post(
        f"/api/v1/series/{series_id}/scrape",
        json={},
    )
    assert scraped.status_code == 200, scraped.text
    scrape_task = wait_for_task(admin_client, scraped.json()["data"]["id"])
    assert scrape_task["status"] == "succeeded"
    assert scrape_task["result"] == {
        "provider": "tmdb",
        "subject_id": "1396",
        "seasons": 1,
        "episodes": 2,
    }

    assert series_rows(admin_client, series_id) == (
        "Show",
        "tmdb",
        "1396",
        "locked",
        9.0,
    )

    detail = admin_client.get(f"/api/v1/series/{series_id}")
    assert detail.status_code == 200
    seasons = detail.json()["data"]["seasons"]
    assert len(seasons) == 1
    assert [episode["title"] for episode in seasons[0]["episodes"]] == [
        "Pilot",
        "Cat's in the Bag...",
    ]


def test_clear_match_and_csrf(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _paths = setup_library(admin_client, media_root)
    admin_client.app.state.provider_registry.register(FakeProvider())
    match_response = admin_client.post(f"/api/v1/libraries/{library['id']}/match")
    wait_for_task(admin_client, match_response.json()["data"]["id"])
    series_id = admin_client.get(
        f"/api/v1/libraries/{library['id']}/series"
    ).json()["data"]["items"][0]["id"]

    cleared = admin_client.delete(f"/api/v1/series/{series_id}/match")
    assert cleared.status_code == 200
    assert cleared.json()["data"]["match_state"] == "unmatched"
    assert cleared.json()["data"]["provider"] is None

    del admin_client.headers["X-CSRF-Token"]
    rejected = admin_client.post(f"/api/v1/libraries/{library['id']}/match")
    assert rejected.status_code == 403
    assert rejected.json()["code"] == 40301


def test_scrape_task_reports_progress(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _paths = setup_library(admin_client, media_root)
    admin_client.app.state.provider_registry.register(FakeProvider())
    match_response = admin_client.post(f"/api/v1/libraries/{library['id']}/match")
    wait_for_task(admin_client, match_response.json()["data"]["id"])
    series_id = admin_client.get(
        f"/api/v1/libraries/{library['id']}/series"
    ).json()["data"]["items"][0]["id"]

    scraped = admin_client.post(f"/api/v1/series/{series_id}/scrape", json={})
    assert scraped.status_code == 200, scraped.text
    task = wait_for_task(admin_client, scraped.json()["data"]["id"])

    assert task["status"] == "succeeded"
    assert task["progress"] == 1.0
    assert task["counts"] == {"done": 2, "total": 2}
