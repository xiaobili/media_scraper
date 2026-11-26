from __future__ import annotations

from dataclasses import replace

from app.domain.models.library import Library
from app.domain.models.media_file import MediaFile
from app.domain.models.series import Series
from app.domain.services.plan_builder import PlanEntry, build_plan
from app.domain.values.media_type import MediaType


def make_library(
    root: str = "/media/tv",
    *,
    write_options: dict[str, object] | None = None,
) -> Library:
    return Library(
        id=1,
        name="TV",
        endpoint_id=1,
        root_path=root,
        media_type=MediaType.TV,
        default_provider="tmdb",
        provider_fallback=[],
        language="zh-CN",
        exclusions={},
        templates={},
        scan_schedule=None,
        auto_execute=False,
        writable=True,
        last_scan_at_ms=None,
        created_at_ms=1,
        updated_at_ms=1,
        write_options=write_options or {},
    )


def make_series(folder_path: str = "/media/tv/Show") -> Series:
    return Series(
        id=7,
        library_id=1,
        folder_path=folder_path,
        parsed_title="Show",
        parsed_year=2008,
        media_type=MediaType.TV,
        provider="tmdb",
        provider_subject_id="1396",
        match_state="matched",
        confidence=0.95,
        title="Show",
        original_title="Show",
        overview=None,
        premiered_date="2008-01-20",
        status="Ended",
        rating=9.0,
        votes=10,
        genres=[],
        studios=[],
        actors=[],
        external_ids={},
        poster_url="https://img/poster.jpg",
        fanart_url="https://img/fanart.jpg",
        total_seasons=1,
        total_episodes=2,
        last_scraped_at_ms=1,
        created_at_ms=1,
        updated_at_ms=1,
    )


def make_media_file(
    episode: int,
    season: int = 1,
    parent: str = "/media/tv/Show/Season 01",
) -> MediaFile:
    return MediaFile(
        id=episode,
        library_id=1,
        endpoint_id=1,
        series_id=7,
        path=f"{parent}/Show.S01E{episode:02d}.mkv",
        parent_path=parent,
        name=f"Show.S01E{episode:02d}.mkv",
        ext=".mkv",
        size_bytes=1,
        mtime_ms=1,
        season_number=season,
        episode_start=episode,
        episode_end=episode,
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
        index_state="active",
        last_scan_task_id=None,
        created_at_ms=1,
        updated_at_ms=1,
    )


def test_archive_dedupes_series_sidecars_across_episodes() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1),
            episode_title="Pilot",
            episode_still_url="https://img/still1.jpg",
            season_poster_url="https://img/season1.jpg",
        ),
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(2),
            episode_title="Episode 2",
            episode_still_url="https://img/still2.jpg",
            season_poster_url="https://img/season1.jpg",
        ),
    ]

    result = build_plan(make_library(), "archive", entries)

    assert [(sidecar.kind, sidecar.dst) for sidecar in result.series_sidecars] == [
        ("series_nfo", "/media/tv/Show (2008)/tvshow.nfo"),
        ("poster", "/media/tv/Show (2008)/poster.jpg"),
        ("fanart", "/media/tv/Show (2008)/fanart.jpg"),
        ("season_poster", "/media/tv/Show (2008)/season01-poster.jpg"),
    ]
    assert result.series_sidecars[3].season == 1


def test_rename_uses_series_folder_path_for_series_sidecars() -> None:
    media = replace(make_media_file(1, parent="/media/tv/Show/Season 01"))
    result = build_plan(
        make_library(),
        "rename_in_place",
        [PlanEntry(series=make_series("/media/tv/Show"), media_file=media)],
    )

    assert result.items[0].dst_path == "/media/tv/Show/Season 01/Show - S01E01.mkv"
    assert [sidecar.dst for sidecar in result.series_sidecars] == [
        "/media/tv/Show/tvshow.nfo",
        "/media/tv/Show/poster.jpg",
        "/media/tv/Show/fanart.jpg",
    ]


def test_season_posters_are_deduped_per_season() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1, season=1),
            season_poster_url="https://img/season1.jpg",
        ),
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1, season=2, parent="/media/tv/Show/Season 02"),
            season_poster_url="https://img/season2.jpg",
        ),
    ]

    result = build_plan(make_library(), "rename_in_place", entries)

    season_posters = [
        sidecar for sidecar in result.series_sidecars if sidecar.kind == "season_poster"
    ]
    assert [(sidecar.dst, sidecar.season) for sidecar in season_posters] == [
        ("/media/tv/Show/season01-poster.jpg", 1),
        ("/media/tv/Show/season02-poster.jpg", 2),
    ]


def test_nfo_switch_off_omits_episode_and_series_nfo() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1),
            episode_still_url="https://img/still1.jpg",
            season_poster_url="https://img/season1.jpg",
        )
    ]
    result = build_plan(
        make_library(write_options={"nfo": False}),
        "archive",
        entries,
    )

    assert "episode_nfo" not in result.items[0].sidecars
    assert all(sidecar.kind != "series_nfo" for sidecar in result.series_sidecars)


def test_images_switch_off_omits_all_image_products() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1),
            episode_still_url="https://img/still1.jpg",
            season_poster_url="https://img/season1.jpg",
        )
    ]
    result = build_plan(
        make_library(write_options={"images": {"enabled": False}}),
        "archive",
        entries,
    )

    assert "images" not in result.items[0].sidecars
    assert all(
        sidecar.kind not in {"poster", "fanart", "season_poster"}
        for sidecar in result.series_sidecars
    )


def test_individual_image_switches_omit_only_matching_products() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1),
            episode_still_url="https://img/still1.jpg",
            season_poster_url="https://img/season1.jpg",
        )
    ]
    result = build_plan(
        make_library(write_options={"images": {"poster": False, "thumb": False}}),
        "archive",
        entries,
    )

    assert "images" not in result.items[0].sidecars
    kinds = {sidecar.kind for sidecar in result.series_sidecars}
    assert kinds == {"series_nfo", "fanart", "season_poster"}
