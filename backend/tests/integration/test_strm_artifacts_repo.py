from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.adapters.db.repositories.strm_artifacts import StrmArtifactRepository
from tests.api.test_sources import create_library, create_local_source


def test_upsert_strm_artifact_is_idempotent(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    (media_root / "tv").mkdir()
    library = create_library(admin_client, source["id"], media_root / "tv")
    repo = StrmArtifactRepository(admin_client.app.state.database)

    first = repo.upsert(
        library_id=library["id"],
        endpoint_id=source["id"],
        series_id=None,
        kind="strm",
        source_path="/media/tv/Show/01.mkv",
        dst_path="/mirror/Show/01.strm",
        content_sha256="h1",
        content_text="http://nas/d/1\n",
        source_url=None,
        size_bytes=5,
        mtime_ms=1000,
        state="active",
        now_ms=1000,
    )
    second = repo.upsert(
        library_id=library["id"],
        endpoint_id=source["id"],
        series_id=None,
        kind="strm",
        source_path="/media/tv/Show/01.mkv",
        dst_path="/mirror/Show/01.strm",
        content_sha256="h2",
        content_text="http://nas/d/2\n",
        source_url=None,
        size_bytes=6,
        mtime_ms=2000,
        state="active",
        now_ms=2000,
    )

    assert second.id == first.id
    rows = repo.list_by_library(library["id"])
    assert len(rows) == 1
    assert rows[0].content_sha256 == "h2"
    assert rows[0].content_text == "http://nas/d/2\n"
    assert repo.count_active_by_library(library["id"]) == 1
    assert repo.get_by_dst(library["id"], "/mirror/Show/01.strm") is not None


def test_mark_unregistered_and_set_state(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    (media_root / "tv").mkdir()
    library = create_library(admin_client, source["id"], media_root / "tv")
    repo = StrmArtifactRepository(admin_client.app.state.database)
    artifact = repo.upsert(
        library_id=library["id"],
        endpoint_id=source["id"],
        series_id=None,
        kind="poster",
        source_path=None,
        dst_path="/mirror/Show/poster.jpg",
        content_sha256=None,
        content_text=None,
        source_url="https://img/p.jpg",
        size_bytes=10,
        mtime_ms=1,
        state="active",
        now_ms=1,
    )

    assert repo.mark_unregistered(library["id"], 2) == 1
    assert repo.list_by_library(library["id"], states=["active"]) == []
    assert repo.list_by_library(library["id"], states=["unregistered"])[0].id == artifact.id

    repo.set_state(artifact.id, "deleted", 3)
    assert repo.list_by_library(library["id"], states=["deleted"])[0].id == artifact.id

    repo.delete_by_library(library["id"])
    assert repo.list_by_library(library["id"]) == []
