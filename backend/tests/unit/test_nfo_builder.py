from __future__ import annotations

import xml.etree.ElementTree as ET

from app.domain.models.episode import Episode
from app.domain.models.season import Season
from app.domain.models.series import Series
from app.domain.services.nfo_builder import (
    EpisodeNfoEntry,
    build_episode_nfo,
    build_tvshow_nfo,
)
from app.domain.values.media_type import MediaType
from app.domain.values.metadata import Actor


def make_series() -> Series:
    return Series(
        id=1,
        library_id=1,
        folder_path="/media/tv/Show",
        parsed_title="Show & Friends",
        parsed_year=2008,
        media_type=MediaType.TV,
        provider="tmdb",
        provider_subject_id="1396",
        match_state="locked",
        confidence=1.0,
        title="Show & Friends",
        original_title="Show & Friends",
        overview="A <plot> & more",
        premiered_date="2008-01-20",
        status="Ended",
        rating=8.9,
        votes=1000,
        genres=["Drama", "Crime"],
        studios=["AMC"],
        actors=[Actor(name="Actor & Co", role="Role", order=0)],
        external_ids={"tmdb": "1396", "imdb": "tt0903747"},
        poster_url="https://example.com/poster.jpg",
        fanart_url="https://example.com/fanart.jpg",
        total_seasons=1,
        total_episodes=2,
        last_scraped_at_ms=1,
        created_at_ms=1,
        updated_at_ms=1,
    )


def make_season() -> Season:
    return Season(
        id=1,
        series_id=1,
        season_number=1,
        provider_season_id="3572",
        name="Season 1",
        overview=None,
        air_date="2008-01-20",
        poster_url=None,
        episode_count=2,
        created_at_ms=1,
        updated_at_ms=1,
    )


def make_episode() -> Episode:
    return Episode(
        id=1,
        season_id=1,
        episode_number=1,
        provider_episode_id="62085",
        title="Pilot",
        overview="First & foremost",
        air_date="2008-01-20",
        runtime_minutes=58,
        still_url="https://example.com/still.jpg",
        rating=8.8,
        created_at_ms=1,
        updated_at_ms=1,
    )


def test_tvshow_nfo_contains_metadata_and_escapes_xml() -> None:
    text = build_tvshow_nfo(make_series(), [make_season()], [make_episode()])
    root = ET.fromstring(text)

    assert root.tag == "tvshow"
    assert root.findtext("title") == "Show & Friends"
    assert root.findtext("plot") == "A <plot> & more"
    assert root.findtext("premiered") == "2008-01-20"
    assert root.findtext("rating") == "8.9"
    assert [node.text for node in root.findall("genre")] == ["Drama", "Crime"]
    assert root.findtext("actor/name") == "Actor & Co"
    assert root.findtext("uniqueid[@type='tmdb']") == "1396"
    assert root.findtext("uniqueid[@type='imdb']") == "tt0903747"
    assert "&amp;" in text


def test_episode_nfo_uses_local_thumb_name_when_given() -> None:
    entries = [
        EpisodeNfoEntry(
            season_number=1,
            episode_number=1,
            title="Pilot",
            still_url="https://example.com/still.jpg",
        )
    ]

    root = ET.fromstring(build_episode_nfo(make_series(), entries, thumb_name="01-thumb.jpg"))

    assert root.findtext("thumb") == "01-thumb.jpg"


def test_episode_nfo_supports_multiple_blocks() -> None:
    entries = [
        EpisodeNfoEntry(
            season_number=1,
            episode_number=1,
            title="Pilot",
            air_date="2008-01-20",
            runtime_minutes=58,
        ),
        EpisodeNfoEntry(
            season_number=1,
            episode_number=2,
            title="Cat's in the Bag...",
            air_date="2008-01-27",
        ),
    ]

    text = build_episode_nfo(make_series(), entries)

    assert text.count("<episodedetails>") == 2
    assert "Pilot" in text
    assert "Cat's in the Bag..." in text
    assert "tt0903747" in text


def test_tvshow_nfo_omits_image_references_when_disabled() -> None:
    text = build_tvshow_nfo(
        make_series(),
        [make_season()],
        [make_episode()],
        poster=False,
        fanart=False,
    )
    root = ET.fromstring(text)

    assert root.find("thumb") is None
    assert root.find("fanart") is None


def test_tvshow_nfo_keeps_enabled_image_references() -> None:
    root = ET.fromstring(
        build_tvshow_nfo(
            make_series(),
            [make_season()],
            [make_episode()],
            poster=True,
            fanart=False,
        )
    )

    assert root.findtext("thumb") == "poster.jpg"
    assert root.find("fanart") is None
