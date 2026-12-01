from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.adapters.db.repositories.strm_artifacts import StrmArtifactRepository
from app.clock import now_ms
from app.domain.services.strm_reconcile import text_sha256
from app.domain.values.media_type import MediaType
from app.domain.values.metadata import EpisodeMetadata, SeasonMetadata, SeriesMetadata
from tests.api.test_sources import create_local_source
from tests.conftest import wait_for_task


def create_openlist(client: TestClient, name: str = "nas") -> dict:
    response = client.post(
        "/api/v1/sources",
        json={
            "name": name,
            "type": "openlist",
            "base_url": "http://nas:5244",
            "auth_mode": "token",
            "token": "jwt",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def seed_openlist_library(
    client: TestClient, tmp_path: Path
) -> tuple[dict, dict, dict, int, int]:
    openlist = create_openlist(client)
    library_response = client.post(
        "/api/v1/libraries",
        json={
            "name": "TV",
            "endpoint_id": openlist["id"],
            "root_path": "/media/tv",
            "media_type": "tv",
        },
    )
    assert library_response.status_code == 200, library_response.text
    library = library_response.json()["data"]
    (tmp_path / "mirror-root").mkdir()
    mirror = create_local_source(client, tmp_path / "mirror-root", name="mirror")
    preflight = client.post(
        f"/api/v1/sources/{mirror['id']}/preflight",
        json={"root_path": str(tmp_path / "mirror-root")},
    )
    assert preflight.status_code == 200, preflight.text

    now = now_ms()
    series = client.app.state.series_repository.upsert(
        library_id=library["id"],
        folder_path="/media/tv/Show",
        parsed_title="Show",
        parsed_year=2008,
        media_type=MediaType.TV,
        parse_confidence=1.0,
        now_ms=now,
    )
    client.app.state.series_repository.update_match(
        series.id,
        provider="tmdb",
        subject_id="1",
        match_state="locked",
        confidence=1.0,
        now_ms=now,
    )
    client.app.state.series_repository.replace_metadata(
        series.id,
        SeriesMetadata(
            provider="tmdb",
            subject_id="1",
            media_type=MediaType.TV,
            title="Show",
            poster_url="https://img/p.jpg",
            fanart_url="https://img/f.jpg",
            seasons=(
                SeasonMetadata(
                    season_number=1,
                    poster_url="https://img/s.jpg",
                    episodes=(
                        EpisodeMetadata(
                            season_number=1,
                            episode_number=1,
                            title="Pilot",
                            still_url="https://img/still.jpg",
                        ),
                    ),
                ),
            ),
        ),
        now,
    )
    media = client.app.state.media_file_repository.upsert(
        library_id=library["id"],
        endpoint_id=openlist["id"],
        series_id=series.id,
        path="/media/tv/Show/Season 01/01.mkv",
        parent_path="/media/tv/Show/Season 01",
        name="01.mkv",
        ext=".mkv",
        size_bytes=5,
        mtime_ms=1000,
        season_number=1,
        episode_start=1,
        episode_end=None,
        episode_title_hint=None,
        quality=None,
        source_tag=None,
        video_codec=None,
        audio_codec=None,
        release_group=None,
        subtitle_language=None,
        version=None,
        parse_state="parsed",
        parse_confidence=1.0,
        now_ms=now,
    )
    return library, openlist, mirror, series.id, media.id


def configure(
    client: TestClient,
    library: dict,
    source: dict,
    mirror: dict,
    root: Path,
    *,
    write_options: dict[str, bool] | None = None,
):
    client.patch(
        f"/api/v1/sources/{source['id']}",
        json={"strm_base_url": "http://nas:5244"},
    )
    body: dict[str, object] = {
        "mode": "local_mirror",
        "endpoint_id": mirror["id"],
        "root_path": str(root),
    }
    if write_options is not None:
        body["write_options"] = write_options
    return client.put(f"/api/v1/libraries/{library['id']}/strm", json=body)


def test_generate_strm_plan_for_matched_openlist_library(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, _, _ = seed_openlist_library(admin_client, tmp_path)
    configure(
        admin_client, library, source, mirror, tmp_path / "mirror-root" / "tv"
    )

    task = admin_client.post(
        f"/api/v1/libraries/{library['id']}/strm-plans", json={}
    ).json()["data"]
    finished = wait_for_task(admin_client, task["id"])

    assert finished["status"] == "succeeded", finished
    plan = admin_client.get(
        f"/api/v1/plans/{finished['result']['plan_id']}"
    ).json()["data"]
    assert plan["kind"] == "strm"
    assert plan["mode"] == "local_mirror"
    item = plan["items"][0]
    assert item["action"] == "strm"
    change = item["sidecars"]["strm"]["changes"][0]
    assert change["kind"] == "strm"
    assert change["change"] == "create"
    assert change["dst"].endswith("Show/Season 01/01.strm")
    assert change["content"] == (
        "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
    )


def test_strm_plan_requires_library_config(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, _, _, _ = seed_openlist_library(admin_client, tmp_path)

    response = admin_client.post(
        f"/api/v1/libraries/{library['id']}/strm-plans", json={}
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_movie_library_rejects_strm_plan(
    admin_client: TestClient, tmp_path: Path
) -> None:
    openlist = create_openlist(admin_client)
    response = admin_client.post(
        "/api/v1/libraries",
        json={
            "name": "Movies",
            "endpoint_id": openlist["id"],
            "root_path": "/media/movies",
            "media_type": "movie",
        },
    )
    library = response.json()["data"]

    created = admin_client.post(
        f"/api/v1/libraries/{library['id']}/strm-plans", json={}
    )

    assert created.status_code == 400


def test_no_changes_succeeds_with_clear_message(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, series_id, media_file_id = seed_openlist_library(
        admin_client, tmp_path
    )
    root = tmp_path / "mirror-root" / "tv"
    configure(
        admin_client,
        library,
        source,
        mirror,
        root,
        write_options={"nfo": False, "poster": False},
    )
    content = "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
    dst = root / "Show/Season 01/01.strm"
    dst.parent.mkdir(parents=True)
    dst.write_text(content, encoding="utf-8")
    stat = dst.stat()
    StrmArtifactRepository(admin_client.app.state.database).upsert(
        library_id=library["id"],
        endpoint_id=mirror["id"],
        series_id=series_id,
        kind="strm",
        source_path="/media/tv/Show/Season 01/01.mkv",
        dst_path=str(dst),
        content_sha256=text_sha256(content),
        content_text=content,
        source_url=None,
        size_bytes=stat.st_size,
        mtime_ms=int(stat.st_mtime * 1000),
        state="active",
        now_ms=now_ms(),
    )

    task = admin_client.post(
        f"/api/v1/libraries/{library['id']}/strm-plans", json={}
    ).json()["data"]
    finished = wait_for_task(admin_client, task["id"])

    assert finished["status"] == "succeeded"
    assert finished["result"].get("plan_id") is None
    assert finished["result"]["items"] == 0
    assert finished["result"]["message"] == "镜像已是最新，没有需要变更的条目"


def test_cleanup_plan_deletes_registered_artifacts(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, mirror, series_id, media_file_id = seed_openlist_library(
        admin_client, tmp_path
    )
    root = tmp_path / "mirror-root" / "tv"
    configure(admin_client, library, source, mirror, root)
    content = "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
    dst = root / "Show/Season 01/01.strm"
    dst.parent.mkdir(parents=True)
    dst.write_text(content, encoding="utf-8")
    stat = dst.stat()
    StrmArtifactRepository(admin_client.app.state.database).upsert(
        library_id=library["id"],
        endpoint_id=mirror["id"],
        series_id=series_id,
        kind="strm",
        source_path="/media/tv/Show/Season 01/01.mkv",
        dst_path=str(dst),
        content_sha256=text_sha256(content),
        content_text=content,
        source_url=None,
        size_bytes=stat.st_size,
        mtime_ms=int(stat.st_mtime * 1000),
        state="active",
        now_ms=now_ms(),
    )

    task = admin_client.post(
        f"/api/v1/libraries/{library['id']}/strm/cleanup-plans"
    ).json()["data"]
    finished = wait_for_task(admin_client, task["id"])

    assert finished["status"] == "succeeded", finished
    plan = admin_client.get(
        f"/api/v1/plans/{finished['result']['plan_id']}"
    ).json()["data"]
    changes = plan["items"][0]["sidecars"]["strm"]["changes"]
    assert any(change["change"] == "delete" for change in changes)
