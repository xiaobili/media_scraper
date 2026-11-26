from __future__ import annotations

import os
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from app.adapters.storage.local import LocalStorage
from app.domain.values.metadata import EpisodeMetadata, SeasonMetadata
from app.errors import StorageError
from tests.api.test_plan_gaps import setup_two_file_library
from tests.api.test_plans import PlanFakeProvider
from tests.conftest import wait_for_task


class ArtworkProvider(PlanFakeProvider):
    def get_series(self, subject_id: str, language: str):
        base = super().get_series(subject_id, language)
        return replace(
            base,
            poster_url="https://img/poster.jpg",
            fanart_url="https://img/fanart.jpg",
            seasons=(
                SeasonMetadata(
                    season_number=1,
                    poster_url="https://img/season1.jpg",
                    episodes=(
                        EpisodeMetadata(
                            season_number=1,
                            episode_number=1,
                            title="Pilot",
                            still_url="https://img/still1.jpg",
                        ),
                        EpisodeMetadata(
                            season_number=1,
                            episode_number=2,
                            title="Episode 2",
                            still_url="https://img/still2.jpg",
                        ),
                    ),
                ),
            ),
        )


class FakeImageFetcher:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def fetch(self, url: str) -> Path:
        self.calls.append(url)
        handle, name = tempfile.mkstemp(suffix=".img")
        os.close(handle)
        Path(name).write_bytes(b"image")
        return Path(name)


def setup_artwork_library(admin_client: TestClient, media_root: Path) -> tuple[dict, int]:
    library, _series = setup_two_file_library(admin_client, media_root)
    # 覆盖同名 provider；匹配已完成，接着用带图片的 provider 刮削即可。
    admin_client.app.state.provider_registry.register(ArtworkProvider())
    series = admin_client.get(
        f"/api/v1/libraries/{library['id']}/series"
    ).json()["data"]["items"][0]
    scraped = admin_client.post(f"/api/v1/series/{series['id']}/scrape", json={})
    wait_for_task(admin_client, scraped.json()["data"]["id"])
    return library, int(series["id"])


def create_confirmed(admin_client: TestClient, library_id: int) -> dict:
    response = admin_client.post(
        f"/api/v1/libraries/{library_id}/plans", json={"mode": "archive"}
    )
    task = wait_for_task(admin_client, response.json()["data"]["id"])
    plan_id = task["result"]["plan_id"]
    admin_client.post(f"/api/v1/plans/{plan_id}/confirm")
    return admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]


def test_series_sidecars_are_listed_once(admin_client: TestClient, media_root: Path) -> None:
    library, _series_id = setup_artwork_library(admin_client, media_root)
    plan = create_confirmed(admin_client, library["id"])

    kinds = [sidecar["kind"] for sidecar in plan["series_sidecars"]]
    assert sorted(kinds) == ["fanart", "poster", "season_poster", "series_nfo"]
    for item in plan["items"]:
        assert "series_nfo" not in item["sidecars"]
        assert all(
            image["kind"] == "thumb"
            for image in item["sidecars"].get("images", [])
        )


def test_execute_writes_and_downloads_series_artifacts_once(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series_id = setup_artwork_library(admin_client, media_root)
    plan = create_confirmed(admin_client, library["id"])
    fetcher = FakeImageFetcher()
    admin_client.app.state.execute_service._image_fetcher = fetcher

    executed = admin_client.post(f"/api/v1/plans/{plan['id']}/execute")
    task = wait_for_task(admin_client, executed.json()["data"]["id"])
    assert task["status"] == "succeeded"

    folder = media_root / "tv/Show (2008)"
    for name in ("tvshow.nfo", "poster.jpg", "fanart.jpg", "season01-poster.jpg"):
        assert (folder / name).exists()
    assert fetcher.calls.count("https://img/poster.jpg") == 1
    assert fetcher.calls.count("https://img/fanart.jpg") == 1
    assert fetcher.calls.count("https://img/season1.jpg") == 1
    assert fetcher.calls.count("https://img/still1.jpg") == 1
    assert fetcher.calls.count("https://img/still2.jpg") == 1
    detail = admin_client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    assert {sidecar["status"] for sidecar in detail["series_sidecars"]} == {"succeeded"}


def test_existing_series_artifact_is_skipped_without_download(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series_id = setup_artwork_library(admin_client, media_root)
    plan = create_confirmed(admin_client, library["id"])
    folder = media_root / "tv/Show (2008)"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "poster.jpg").write_bytes(b"existing")
    fetcher = FakeImageFetcher()
    admin_client.app.state.execute_service._image_fetcher = fetcher

    executed = admin_client.post(f"/api/v1/plans/{plan['id']}/execute")
    wait_for_task(admin_client, executed.json()["data"]["id"])

    assert "https://img/poster.jpg" not in fetcher.calls
    detail = admin_client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    by_kind = {
        sidecar["kind"]: sidecar["status"] for sidecar in detail["series_sidecars"]
    }
    assert by_kind["poster"] == "skipped"
    assert (folder / "poster.jpg").read_bytes() == b"existing"


def test_storage_exists_error_is_isolated_to_one_series_sidecar(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series_id = setup_artwork_library(admin_client, media_root)
    plan = create_confirmed(admin_client, library["id"])
    admin_client.app.state.execute_service._image_fetcher = FakeImageFetcher()
    original = LocalStorage.exists

    def flaky_exists(self, path: str) -> bool:
        if path.endswith("tvshow.nfo"):
            raise StorageError("boom")
        return original(self, path)

    monkeypatch.setattr(LocalStorage, "exists", flaky_exists)
    executed = admin_client.post(f"/api/v1/plans/{plan['id']}/execute")
    task = wait_for_task(admin_client, executed.json()["data"]["id"])
    assert task["status"] == "partial"

    detail = admin_client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    assert detail["status"] == "partial"
    assert all(item["status"] == "succeeded" for item in detail["items"])
    by_kind = {sidecar["kind"]: sidecar for sidecar in detail["series_sidecars"]}
    assert by_kind["series_nfo"]["status"] == "failed"
    assert by_kind["series_nfo"]["error_message"] == "boom"
    for kind in ("poster", "fanart", "season_poster"):
        assert by_kind[kind]["status"] == "succeeded"


def test_series_sidecar_failure_makes_plan_partial_then_retry_recovers(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series_id = setup_artwork_library(admin_client, media_root)
    plan = create_confirmed(admin_client, library["id"])
    service = admin_client.app.state.execute_service
    service._image_fetcher = FakeImageFetcher()
    original = service._upload_bytes

    def flaky(plan_obj, item, storage, dst, content):
        if dst.endswith("tvshow.nfo"):
            raise StorageError("boom")
        return original(plan_obj, item, storage, dst, content)

    monkeypatch.setattr(service, "_upload_bytes", flaky)
    executed = admin_client.post(f"/api/v1/plans/{plan['id']}/execute")
    first = wait_for_task(admin_client, executed.json()["data"]["id"])
    assert first["status"] == "partial"
    detail = admin_client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    assert detail["status"] == "partial"
    assert all(item["status"] == "succeeded" for item in detail["items"])

    monkeypatch.setattr(service, "_upload_bytes", original)
    retried = admin_client.post(f"/api/v1/plans/{plan['id']}/retry-failed")
    second = wait_for_task(admin_client, retried.json()["data"]["id"])
    assert second["status"] == "succeeded"
    detail = admin_client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    assert detail["status"] == "completed"
    assert (media_root / "tv/Show (2008)/tvshow.nfo").exists()


def test_write_options_are_snapshotted_into_the_plan(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series_id = setup_artwork_library(admin_client, media_root)
    plan = create_confirmed(admin_client, library["id"])
    admin_client.patch(
        f"/api/v1/libraries/{library['id']}",
        json={"write_options": {"images": {"enabled": False}}},
    )
    fetcher = FakeImageFetcher()
    admin_client.app.state.execute_service._image_fetcher = fetcher

    executed = admin_client.post(f"/api/v1/plans/{plan['id']}/execute")
    task = wait_for_task(admin_client, executed.json()["data"]["id"])

    assert task["status"] == "succeeded"
    folder = media_root / "tv/Show (2008)"
    assert (folder / "poster.jpg").exists()
    assert (folder / "fanart.jpg").exists()
    assert (folder / "season01-poster.jpg").exists()
    assert fetcher.calls


def test_images_disabled_plan_writes_no_images_and_nfo_omits_references(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series_id = setup_artwork_library(admin_client, media_root)
    admin_client.patch(
        f"/api/v1/libraries/{library['id']}",
        json={"write_options": {"images": {"enabled": False}}},
    )
    plan = create_confirmed(admin_client, library["id"])
    fetcher = FakeImageFetcher()
    admin_client.app.state.execute_service._image_fetcher = fetcher

    executed = admin_client.post(f"/api/v1/plans/{plan['id']}/execute")
    task = wait_for_task(admin_client, executed.json()["data"]["id"])

    assert task["status"] == "succeeded"
    folder = media_root / "tv/Show (2008)"
    assert (folder / "tvshow.nfo").exists()
    assert not (folder / "poster.jpg").exists()
    assert not (folder / "fanart.jpg").exists()
    assert not (folder / "season01-poster.jpg").exists()
    assert fetcher.calls == []
    root = ET.fromstring((folder / "tvshow.nfo").read_text(encoding="utf-8"))
    assert root.find("thumb") is None
    assert root.find("fanart") is None
