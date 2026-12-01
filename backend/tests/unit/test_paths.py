from __future__ import annotations

import pytest

from app.domain.values.paths import (
    is_within,
    normalize_path,
    overlaps,
    path_identity,
    path_key,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("/media/tv", "/media/tv"),
        ("/media/tv/", "/media/tv"),
        ("/media//tv", "/media/tv"),
        ("/media/./tv", "/media/tv"),
        ("/", "/"),
    ],
)
def test_normalize_path(raw: str, expected: str) -> None:
    assert normalize_path(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["media/tv", "/media/../etc", "/media/tv\x00", "C:\\media\\tv", ""],
)
def test_normalize_path_rejects_invalid_paths(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_path(raw)


def test_path_key_is_nfc_and_casefolded() -> None:
    assert path_key("/Media/TV/É") == path_key("/media/tv/e\u0301")


def test_path_identity_preserves_case_but_normalizes_nfc() -> None:
    assert path_identity("/Media/TV/é") == path_identity("/Media/TV/é")
    assert path_identity("/media/tv/a.mkv") != path_identity("/media/tv/A.mkv")


def test_is_within_uses_path_boundaries() -> None:
    assert is_within("/media/tv", "/media/tv/show")
    assert is_within("/media/tv", "/media/tv")
    assert not is_within("/media/tv", "/media/tv2/show")
    assert not is_within("/media/tv", "/media")


def test_overlaps_detects_ancestor_and_descendant() -> None:
    assert overlaps("/media/tv", "/media/tv/show")
    assert overlaps("/media/tv/show", "/media/tv")
    assert not overlaps("/media/tv", "/media/movies")
    assert not overlaps("/media/tv", "/media/tv2")
