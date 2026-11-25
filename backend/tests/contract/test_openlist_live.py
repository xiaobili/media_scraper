from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from contextlib import suppress
from itertools import islice
from pathlib import Path

import httpx
import pytest

from app.adapters.storage.openlist import OpenListStorage, login_openlist

LIVE_URL = os.environ.get("MS_OPENLIST_LIVE_URL", "").rstrip("/")
LIVE_TOKEN = os.environ.get("MS_OPENLIST_LIVE_TOKEN", "")
LIVE_USERNAME = os.environ.get("MS_OPENLIST_LIVE_USERNAME", "")
LIVE_PASSWORD = os.environ.get("MS_OPENLIST_LIVE_PASSWORD", "")
LIVE_READ_PATH = os.environ.get("MS_OPENLIST_LIVE_READ_PATH", "/")
LIVE_WRITE_PATH = os.environ.get("MS_OPENLIST_LIVE_WRITE_PATH", "").rstrip("/")
LIST_LIMIT = 50

pytestmark = [
    pytest.mark.skipif(
        not LIVE_URL,
        reason="set MS_OPENLIST_LIVE_URL to run live OpenList tests",
    ),
    pytest.mark.skipif(
        not LIVE_TOKEN and not (LIVE_USERNAME and LIVE_PASSWORD),
        reason="set MS_OPENLIST_LIVE_TOKEN or MS_OPENLIST_LIVE_USERNAME/PASSWORD",
    ),
]


@pytest.fixture(scope="module")
def storage() -> Iterator[OpenListStorage]:
    token = LIVE_TOKEN or login_openlist(LIVE_URL, LIVE_USERNAME, LIVE_PASSWORD)
    with httpx.Client(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
        yield OpenListStorage(base_url=LIVE_URL, token=token, client=client)


def test_live_listing_and_stat(storage: OpenListStorage) -> None:
    entries = list(islice(storage.list_files(LIVE_READ_PATH), LIST_LIMIT))
    if not entries:
        pytest.skip(f"no files under {LIVE_READ_PATH!r}")

    for entry in entries:
        assert entry.path.startswith("/")
        assert entry.path.endswith(entry.name)
        assert entry.size_bytes >= 0

    target = entries[0]
    assert storage.exists(target.path) is True
    stat = storage.stat(target.path)
    assert stat.path == target.path
    assert stat.name == target.name
    assert stat.size_bytes == target.size_bytes


@pytest.mark.skipif(
    not LIVE_WRITE_PATH,
    reason="set MS_OPENLIST_LIVE_WRITE_PATH to a disposable directory",
)
def test_live_write_roundtrip(
    storage: OpenListStorage, tmp_path: Path
) -> None:
    base = f"{LIVE_WRITE_PATH}/ms-live-{uuid.uuid4().hex}"
    season = f"{base}/Season 01"
    archive = f"{base}/Archive"
    created_dirs: list[str] = []
    created_files: list[str] = []

    local = tmp_path / "episode.nfo"
    local.write_text("<episodedetails><title>Pilot</title></episodedetails>", encoding="utf-8")
    other = tmp_path / "other.nfo"
    other.write_text("x" * 2048, encoding="utf-8")
    bigger = tmp_path / "bigger.nfo"
    bigger.write_text("y" * 4096, encoding="utf-8")

    try:
        assert storage.mkdir(base) is True
        created_dirs.append(base)
        assert storage.mkdir(base, exist_ok=True) is False
        assert storage.mkdir(season) is True
        created_dirs.append(season)
        assert storage.mkdir(archive) is True
        created_dirs.append(archive)

        uploaded = f"{season}/episode.nfo"
        assert storage.upload(str(local), uploaded) is True
        created_files.append(uploaded)
        assert storage.stat(uploaded).size_bytes == local.stat().st_size
        assert storage.exists(uploaded) is True

        renamed = f"{season}/Show - S01E01.nfo"
        assert storage.rename(uploaded, renamed) is True
        created_files[-1] = renamed
        assert storage.exists(uploaded) is False
        assert storage.exists(renamed) is True

        assert storage.move(renamed, archive) is True
        created_files[-1] = f"{archive}/Show - S01E01.nfo"
        assert storage.exists(created_files[-1]) is True
        assert storage.is_dir_empty(season) is True

        overwrite_target = f"{archive}/other.nfo"
        assert storage.upload(str(other), overwrite_target) is True
        created_files.append(overwrite_target)
        assert storage.upload(str(bigger), overwrite_target, overwrite=True) is True
        assert storage.stat(overwrite_target).size_bytes == bigger.stat().st_size
    finally:
        for path in reversed(created_files):
            with suppress(Exception):
                storage.delete(path)
        for directory in reversed(created_dirs):
            with suppress(Exception):
                storage.delete(directory)

    assert storage.exists(base) is False
