from __future__ import annotations

import pytest

from app.domain.services.strm_layout import (
    relative_inside,
    series_folder_dst,
    strm_dst,
)


def test_strm_dst_keeps_source_tree_and_changes_extension() -> None:
    assert (
        strm_dst("/mirror/tv", "/media/tv", "/media/tv/Show/Season 01/01.mkv")
        == "/mirror/tv/Show/Season 01/01.strm"
    )


def test_strm_dst_rejects_outside_root() -> None:
    with pytest.raises(ValueError):
        strm_dst("/mirror/tv", "/media/tv", "/media/other/01.mkv")


def test_series_folder_dst_skips_library_root() -> None:
    assert (
        series_folder_dst("/mirror/tv", "/media/tv", "/media/tv/Show")
        == "/mirror/tv/Show"
    )
    assert series_folder_dst("/mirror/tv", "/media/tv", "/media/tv") is None


def test_relative_inside_normalizes_and_rejects_traversal() -> None:
    assert relative_inside("/media/tv/", "/media/tv/Show/01.mkv") == "Show/01.mkv"
    with pytest.raises(ValueError):
        relative_inside("/media/tv", "/media/tv/../other/01.mkv")
    with pytest.raises(ValueError):
        relative_inside("/media/tv", "/media/tv")


def test_strm_dst_uses_last_suffix_only() -> None:
    assert (
        strm_dst("/mirror", "/media", "/media/Show.S01E01.mkv")
        == "/mirror/Show.S01E01.strm"
    )
