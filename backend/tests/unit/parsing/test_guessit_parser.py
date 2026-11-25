from __future__ import annotations

from dataclasses import dataclass

import pytest

from app.adapters.parsing.guessit_parser import GuessitParser
from app.domain.values.media_type import MediaType


@dataclass(frozen=True)
class Expected:
    recognized: bool = True
    title: str | None = None
    year: int | None = None
    season: int | None = None
    episode_start: int | None = None
    episode_end: int | None = None
    episode_title: str | None = None
    quality: str | None = None
    source: str | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    release_group: str | None = None
    subtitle_language: str | None = None
    version: int | None = None
    is_special: bool = False


CASES: list[tuple[str, MediaType, Expected]] = [
    (
        "Breaking.Bad.S01E01.1080p.BluRay.x264.mkv",
        MediaType.TV,
        Expected(
            title="Breaking Bad",
            season=1,
            episode_start=1,
            episode_end=1,
            quality="1080p",
            source="Blu-ray",
            video_codec="H.264",
        ),
    ),
    (
        "绝命毒师 第1季 第02集.mp4",
        MediaType.TV,
        Expected(
            title="绝命毒师",
            season=1,
            episode_start=2,
            episode_end=2,
        ),
    ),
    (
        "Show/s01e03.pilot.hdtv.mkv",
        MediaType.TV,
        Expected(
            title="Show",
            season=1,
            episode_start=3,
            episode_end=3,
            episode_title="pilot",
            source="HDTV",
        ),
    ),
    (
        "Show/Season 01/01.mp4",
        MediaType.TV,
        Expected(title="Show", season=1, episode_start=1, episode_end=1),
    ),
    (
        "Show/Season 01/01-4k.mp4",
        MediaType.TV,
        Expected(
            title="Show",
            season=1,
            episode_start=1,
            episode_end=1,
            quality="2160p",
        ),
    ),
    (
        "Show/Season 01/01~4k.mp4",
        MediaType.TV,
        Expected(
            title="Show",
            season=1,
            episode_start=1,
            episode_end=1,
            quality="2160p",
        ),
    ),
    (
        "Show/Show.S01E01-E02.720p.WEB-DL.mkv",
        MediaType.TV,
        Expected(
            title="Show",
            season=1,
            episode_start=1,
            episode_end=2,
            quality="720p",
            source="Web",
        ),
    ),
    (
        "Show.1x03.mkv",
        MediaType.TV,
        Expected(title="Show", season=1, episode_start=3, episode_end=3),
    ),
    (
        "[SubsPlease] Anime - 07 [1080p].mkv",
        MediaType.ANIME,
        Expected(
            title="Anime",
            season=1,
            episode_start=7,
            episode_end=7,
            quality="1080p",
            release_group="SubsPlease",
        ),
    ),
    (
        "Anime 第二季 第十二集.mkv",
        MediaType.ANIME,
        Expected(title="Anime", season=2, episode_start=12, episode_end=12),
    ),
    (
        "Show.S00E01.Special.mkv",
        MediaType.TV,
        Expected(
            title="Show",
            season=0,
            episode_start=1,
            episode_end=1,
            episode_title="Special",
            is_special=True,
        ),
    ),
    (
        "Show.OVA.01.mkv",
        MediaType.ANIME,
        Expected(title="Show", season=0, episode_start=1, episode_end=1, is_special=True),
    ),
    (
        "Show.2023.1080p.mkv",
        MediaType.MOVIE,
        Expected(title="Show", year=2023, quality="1080p"),
    ),
    (
        "random_video.mp4",
        MediaType.TV,
        Expected(recognized=False),
    ),
    (
        "Show.SP01.mkv",
        MediaType.TV,
        Expected(title="Show", season=0, episode_start=1, episode_end=1, is_special=True),
    ),
    (
        "Show.第01-02集.mkv",
        MediaType.TV,
        Expected(title="Show", season=1, episode_start=1, episode_end=2),
    ),
    (
        "Show 第1季 第01-02集.mkv",
        MediaType.TV,
        Expected(title="Show", season=1, episode_start=1, episode_end=2),
    ),
    (
        "Show.S01.mkv",
        MediaType.TV,
        Expected(recognized=False),
    ),
    (
        "Show.S01E01E02.mkv",
        MediaType.TV,
        Expected(title="Show", season=1, episode_start=1, episode_end=2),
    ),
    (
        "Show.S01E01-E02.E03.mkv",
        MediaType.TV,
        Expected(title="Show", season=1, episode_start=1, episode_end=3),
    ),
    (
        "[Group] Show - 01 [1080p][CHS].mkv",
        MediaType.TV,
        Expected(
            title="Show",
            season=1,
            episode_start=1,
            episode_end=1,
            quality="1080p",
            release_group="Group",
            subtitle_language="zh-Hans",
        ),
    ),
    (
        "【字幕组】Show - 01 [1080p].mkv",
        MediaType.TV,
        Expected(
            title="Show",
            season=1,
            episode_start=1,
            episode_end=1,
            quality="1080p",
            release_group="字幕组",
        ),
    ),
    (
        "Show/特别篇/01.mp4",
        MediaType.TV,
        Expected(title="Show", season=0, episode_start=1, episode_end=1, is_special=True),
    ),
    (
        "Show/OVA/01.mp4",
        MediaType.ANIME,
        Expected(title="Show", season=0, episode_start=1, episode_end=1, is_special=True),
    ),
    (
        "Show 特别篇 01.mkv",
        MediaType.TV,
        Expected(title="Show", season=0, episode_start=1, episode_end=1, is_special=True),
    ),
    (
        "Show.S01E01.1080p.WEB-DL.DDP5.1.H.264-GROUP.mkv",
        MediaType.TV,
        Expected(
            title="Show",
            season=1,
            episode_start=1,
            episode_end=1,
            quality="1080p",
            source="Web",
            video_codec="H.264",
            audio_codec="Dolby Digital Plus",
            release_group="GROUP",
        ),
    ),
    (
        "Show - 01v2.mkv",
        MediaType.TV,
        Expected(
            title="Show",
            season=1,
            episode_start=1,
            episode_end=1,
            version=2,
        ),
    ),
    (
        "Movie.2023.2160p.mkv",
        MediaType.MOVIE,
        Expected(title="Movie", year=2023, quality="2160p"),
    ),
]


@pytest.mark.parametrize(("path", "media_type", "expected"), CASES)
def test_guessit_parser_golden_cases(
    path: str, media_type: MediaType, expected: Expected
) -> None:
    result = GuessitParser().parse(path, media_type)

    assert result.recognized is expected.recognized, result
    if not expected.recognized:
        return
    assert result.title == expected.title
    assert result.year == expected.year
    assert result.season == expected.season
    assert result.episode_start == expected.episode_start
    assert result.episode_end == expected.episode_end
    assert result.episode_title == expected.episode_title
    assert result.quality == expected.quality
    assert result.source == expected.source
    assert result.video_codec == expected.video_codec
    assert result.audio_codec == expected.audio_codec
    assert result.release_group == expected.release_group
    assert result.subtitle_language == expected.subtitle_language
    assert result.version == expected.version
    assert result.is_special is expected.is_special


def test_non_contiguous_episodes_are_unrecognized() -> None:
    result = GuessitParser().parse("Show.S01E01E03.mkv", MediaType.TV)

    assert result.recognized is False
    assert "连续" in (result.reason or "")


def test_movie_library_rejects_episode_shaped_file() -> None:
    result = GuessitParser().parse("Show.S01E01.1080p.mkv", MediaType.MOVIE)

    assert result.recognized is False
