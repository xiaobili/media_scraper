from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.adapters.storage.base import StorageEntry
from tests.api.test_sources import create_local_source


def create_library(
    client: TestClient, endpoint_id: int, root: Path, name: str = "TV"
) -> dict:
    response = client.post(
        "/api/v1/libraries",
        json={
            "name": name,
            "endpoint_id": endpoint_id,
            "root_path": str(root),
            "media_type": "tv",
            "exclusions": {"min_size_bytes": 0},
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def write_file(root: Path, relative: str, content: bytes = b"x") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def db_rows(client: TestClient, sql: str, params: tuple = ()) -> list[tuple]:
    with client.app.state.database.read() as connection:
        return connection.exec_driver_sql(sql, params).all()


def test_scan_indexes_files_groups_series_and_excludes_noise(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
    library = create_library(admin_client, source["id"], library_root)

    write_file(library_root, "Show/Season 01/Show.S01E01.1080p.mkv")
    write_file(library_root, "Show/Season 01/Show.S01E02.1080p.mkv")
    write_file(library_root, "Show/Season 02/Show.S02E01.mkv")
    write_file(library_root, "Show/Season 01/Show.S01E03-E04.mkv")
    write_file(library_root, "Other/Other.S01E01.mkv")
    write_file(library_root, "random_video.mp4")
    write_file(library_root, "Show/Season 01/sample.mkv")
    write_file(library_root, "Show/Season 01/notes.txt")
    write_file(library_root, ".hidden/secret.mkv")

    result = admin_client.app.state.scan_service.scan_library(library["id"])

    assert result.scanned_files == 9
    assert result.indexed == 6
    assert result.parsed == 5
    assert result.unrecognized == 1
    assert result.excluded == 2
    assert result.non_video == 1
    assert result.series_count == 2

    assert db_rows(
        admin_client,
        "SELECT count(*) FROM series WHERE library_id = ?",
        (library["id"],),
    ) == [(2,)]
    assert db_rows(
        admin_client,
        "SELECT count(*) FROM media_files WHERE library_id = ?",
        (library["id"],),
    ) == [(6,)]

    show_counts = db_rows(
        admin_client,
        "SELECT count(*) FROM media_files WHERE name LIKE 'Show%'",
    )
    assert show_counts == [(4,)]

    multi = db_rows(
        admin_client,
        "SELECT season_number, episode_start, episode_end FROM media_files "
        "WHERE name = 'Show.S01E03-E04.mkv'",
    )
    assert multi == [(1, 3, 4)]

    unrecognized = db_rows(
        admin_client,
        "SELECT parse_state, series_id FROM media_files WHERE name = 'random_video.mp4'",
    )
    assert unrecognized == [("unrecognized", None)]


def test_rescan_is_idempotent_and_marks_missing_files(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
    library = create_library(admin_client, source["id"], library_root)
    first = write_file(library_root, "Show/Season 01/Show.S01E01.mkv")
    write_file(library_root, "Show/Season 01/Show.S01E02.mkv")

    initial = admin_client.app.state.scan_service.scan_library(library["id"])
    again = admin_client.app.state.scan_service.scan_library(library["id"])

    assert initial.indexed == 2
    assert again.indexed == 2
    assert again.missing == 0
    assert db_rows(
        admin_client,
        "SELECT count(*) FROM media_files WHERE library_id = ?",
        (library["id"],),
    ) == [(2,)]

    first.unlink()
    missing = admin_client.app.state.scan_service.scan_library(library["id"])

    assert missing.missing == 1
    assert db_rows(
        admin_client,
        "SELECT index_state FROM media_files WHERE name = 'Show.S01E01.mkv'",
    ) == [("missing",)]


@pytest.mark.parametrize("full", [False, True])
def test_scan_refreshes_cached_listing_before_marking_missing_files(
    admin_client: TestClient, media_root: Path, monkeypatch, full: bool
) -> None:
    source = create_local_source(admin_client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
    library = create_library(admin_client, source["id"], library_root)
    episode = write_file(library_root, "Show/Season 01/Show.S01E01.mkv")
    admin_client.app.state.scan_service.scan_library(library["id"])
    stat = episode.stat()
    episode.unlink()

    stale_entry = StorageEntry(
        path=episode.as_posix(),
        relative_path="Show/Season 01/Show.S01E01.mkv",
        name=episode.name,
        size_bytes=1,
        mtime_ms=stat.st_mtime_ns // 1_000_000,
        ext=".mkv",
    )

    class CachedListing:
        def exists(self, path: str) -> bool:
            return True

        def list_files(
            self, start: str | None = None, *, refresh: bool = False
        ) -> list[StorageEntry]:
            return [] if refresh else [stale_entry]

    service = admin_client.app.state.scan_service
    monkeypatch.setattr(
        service._storage_factory, "for_source", lambda _source: CachedListing()
    )

    result = service.scan_library(library["id"], full=full)

    assert result.missing == 1
    assert db_rows(
        admin_client,
        "SELECT index_state FROM media_files WHERE name = 'Show.S01E01.mkv'",
    ) == [("missing",)]


def test_subdirectory_scan_does_not_touch_other_areas(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    library_root = media_root / "tv"
    library_root.mkdir()
    library = create_library(admin_client, source["id"], library_root)
    write_file(library_root, "Show/Season 01/Show.S01E01.mkv")
    admin_client.app.state.scan_service.scan_library(library["id"])

    write_file(library_root, "Other/Season 01/Other.S01E01.mkv")
    result = admin_client.app.state.scan_service.scan_library(
        library["id"], sub_path="Other"
    )

    assert result.indexed == 1
    assert result.missing == 0
    assert db_rows(
        admin_client,
        "SELECT index_state FROM media_files WHERE name = 'Show.S01E01.mkv'",
    ) == [("active",)]
    assert db_rows(
        admin_client,
        "SELECT count(*) FROM media_files WHERE name = 'Other.S01E01.mkv'",
    ) == [(1,)]
