from __future__ import annotations

import pytest

from app.domain.services.media_layout import season_number_from_dir, series_relative_folder


@pytest.mark.parametrize(
    ("relative", "expected"),
    [
        ("Show/Season 01/01.mkv", ("Show", False)),
        ("Show/S02/01.mkv", ("Show", False)),
        ("Show/第一季/01.mkv", ("Show", False)),
        ("Show/特别篇/01.mkv", ("Show", True)),
        ("Show/OVA/01.mkv", ("Show", True)),
        ("Show/01.mkv", ("Show", False)),
        ("01.mkv", (".", False)),
    ],
)
def test_series_relative_folder(relative: str, expected: tuple[str, bool]) -> None:
    assert series_relative_folder(relative) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Season 01", 1),
        ("S02", 2),
        ("第一季", 1),
        ("第十二季", 12),
        ("Show", None),
    ],
)
def test_season_number_from_dir(name: str, expected: int | None) -> None:
    assert season_number_from_dir(name) == expected
