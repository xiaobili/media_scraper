from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import replace

from app.domain.models.episode import Episode
from app.domain.models.season import Season
from app.domain.services.strm_planner import expected_artifacts
from app.domain.values.strm import StrmMirrorConfig, StrmWriteOptions
from tests.unit.test_task_progress import make_library, make_media_file, make_series


def make_show(**overrides):
    series = replace(
        make_series(),
        folder_path="/media/tv/Show",
        parsed_title="Show",
        title="Show",
        poster_url="https://img/p.jpg",
    )
    return replace(series, **overrides) if overrides else series


def make_season(number: int = 1, *, poster_url: str | None = None) -> Season:
    return Season(
        id=number,
        series_id=10,
        season_number=number,
        provider_season_id=None,
        name=None,
        overview=None,
        air_date=None,
        poster_url=poster_url,
        episode_count=None,
        created_at_ms=1,
        updated_at_ms=1,
    )


def make_episode(
    number: int = 1, *, title: str | None = None, still_url: str | None = None
) -> Episode:
    return Episode(
        id=number,
        season_id=1,
        episode_number=number,
        provider_episode_id=None,
        title=title,
        overview=None,
        air_date=None,
        runtime_minutes=None,
        still_url=still_url,
        rating=None,
        created_at_ms=1,
        updated_at_ms=1,
    )


def make_media(**overrides):
    kwargs = {
        "season": overrides.pop("season", 1),
        "parent": overrides.pop("parent", "/media/tv/Show/Season 01"),
        "path": overrides.pop("path", "/media/tv/Show/Season 01/01.mkv"),
        "name": overrides.pop("name", "01.mkv"),
        "episode_end": overrides.pop("episode_end", None),
    }
    media = make_media_file(1, **kwargs)
    return replace(media, **overrides) if overrides else media


def build(
    *,
    options: StrmWriteOptions | None = None,
    series=None,
    media=None,
    seasons=None,
    episodes=None,
):
    series = series or make_show()
    media = media or make_media()
    return expected_artifacts(
        library=make_library(root="/media/tv"),
        config=StrmMirrorConfig(
            "local_mirror", 2, "/mirror/tv", options or StrmWriteOptions()
        ),
        base_url="http://nas:5244",
        url_template=None,
        series=[series],
        media_files=[media],
        seasons_by_series={series.id: seasons or [make_season(1)]},
        episodes_by_series={series.id: episodes or [make_episode(1, title="Pilot")]},
    )


def test_expected_artifacts_for_tv_series() -> None:
    specs = build()
    kinds = {spec.kind for spec in specs}
    assert kinds == {"strm", "episode_nfo", "series_nfo", "poster"}
    strm = next(spec for spec in specs if spec.kind == "strm")
    assert strm.dst_path == "/mirror/tv/Show/Season 01/01.strm"
    assert strm.content_text == "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
    series_nfo = next(spec for spec in specs if spec.kind == "series_nfo")
    assert series_nfo.dst_path == "/mirror/tv/Show/tvshow.nfo"
    poster = next(spec for spec in specs if spec.kind == "poster")
    assert poster.source_url == "https://img/p.jpg"


def test_multi_episode_file_produces_one_strm_and_two_nfo_blocks() -> None:
    media = make_media(
        episode_end=2,
        path="/media/tv/Show/Season 01/01-02.mkv",
        name="01-02.mkv",
    )
    specs = build(
        media=media,
        episodes=[make_episode(1, title="Pilot"), make_episode(2, title="Second")],
    )
    strms = [spec for spec in specs if spec.kind == "strm"]
    assert len(strms) == 1
    assert strms[0].dst_path == "/mirror/tv/Show/Season 01/01-02.strm"
    nfo = next(spec for spec in specs if spec.kind == "episode_nfo")
    assert nfo.content_text is not None
    assert nfo.content_text.count("<episodedetails>") == 2


def test_loose_file_has_no_series_level_artifacts() -> None:
    media = make_media(
        parent="/media/tv",
        path="/media/tv/01.mkv",
        name="01.mkv",
        season=1,
    )
    series = make_show(folder_path="/media/tv")
    specs = build(series=series, media=media)
    assert {spec.kind for spec in specs} == {"strm", "episode_nfo"}


def test_all_optional_writes_disabled_yields_only_strm() -> None:
    specs = build(
        options=StrmWriteOptions(
            nfo=False, poster=False, fanart=False, season_poster=False, thumb=False
        )
    )
    assert [spec.kind for spec in specs] == ["strm"]


def test_unmatched_series_is_excluded() -> None:
    assert build(series=make_show(match_state="unmatched")) == []


def test_optional_artifacts_and_local_thumb_reference() -> None:
    series = make_show(fanart_url="https://img/f.jpg")
    media = make_media()
    specs = build(
        options=StrmWriteOptions(
            nfo=True, poster=True, fanart=True, season_poster=True, thumb=True
        ),
        series=series,
        media=media,
        seasons=[make_season(1, poster_url="https://img/s.jpg")],
        episodes=[make_episode(1, title="Pilot", still_url="https://img/still.jpg")],
    )
    kinds = {spec.kind for spec in specs}
    assert {"fanart", "season_poster", "thumb"} <= kinds
    thumb = next(spec for spec in specs if spec.kind == "thumb")
    assert thumb.dst_path == "/mirror/tv/Show/Season 01/01-thumb.jpg"
    nfo = next(spec for spec in specs if spec.kind == "episode_nfo")
    root = ET.fromstring(nfo.content_text or "")
    assert root.findtext("thumb") == "01-thumb.jpg"
