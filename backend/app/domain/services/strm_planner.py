from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from app.domain.models.episode import Episode
from app.domain.models.library import Library
from app.domain.models.media_file import MediaFile
from app.domain.models.season import Season
from app.domain.models.series import Series
from app.domain.services.media_layout import season_number_from_dir
from app.domain.services.nfo_builder import (
    build_episode_nfo,
    build_tvshow_nfo,
    episode_entries_for_range,
)
from app.domain.services.strm_layout import (
    relative_inside,
    series_folder_dst,
    strm_dst,
)
from app.domain.services.strm_url import build_play_url
from app.domain.values.paths import path_key
from app.domain.values.strm import StrmMirrorConfig


@dataclass(frozen=True, slots=True)
class StrmArtifactSpec:
    kind: str
    dst_path: str
    source_path: str | None
    series_id: int | None
    media_file_id: int
    content_text: str | None = None
    source_url: str | None = None


def expected_artifacts(
    *,
    library: Library,
    config: StrmMirrorConfig,
    base_url: str,
    url_template: str | None,
    series: list[Series],
    media_files: list[MediaFile],
    seasons_by_series: dict[int, list[Season]],
    episodes_by_series: dict[int, list[Episode]],
) -> list[StrmArtifactSpec]:
    series_by_id = {row.id: row for row in series}
    options = config.write_options
    specs: list[StrmArtifactSpec] = []
    series_specs: dict[str, StrmArtifactSpec] = {}
    representative: dict[int, int] = {}
    media_by_season: dict[tuple[int, int], MediaFile] = {}

    eligible: list[MediaFile] = []
    for media in media_files:
        series_id = media.series_id
        if series_id is None:
            continue
        row = series_by_id.get(series_id)
        if row is None or row.match_state not in {"matched", "locked"}:
            continue
        if media.index_state != "active" or media.parse_state not in {
            "parsed",
            "manual",
        }:
            continue
        eligible.append(media)

    for media in eligible:
        series_id = media.series_id
        assert series_id is not None
        representative[series_id] = min(
            representative.get(series_id, media.id), media.id
        )
        season_number = media.season_number if media.season_number is not None else 1
        media_by_season.setdefault((series_id, season_number), media)

    for media in eligible:
        series_id = media.series_id
        assert series_id is not None
        row = series_by_id[series_id]
        seasons = seasons_by_series.get(row.id, [])
        episodes = episodes_by_series.get(row.id, [])
        season_number = media.season_number if media.season_number is not None else 1
        dst = strm_dst(config.root_path, library.root_path, media.path)
        content = (
            build_play_url(
                base_url=base_url,
                url_template=url_template,
                source_path=media.path,
            )
            + "\n"
        )
        specs.append(
            StrmArtifactSpec(
                kind="strm",
                dst_path=dst,
                source_path=media.path,
                series_id=row.id,
                media_file_id=media.id,
                content_text=content,
            )
        )

        stem = PurePosixPath(dst).stem
        still_url = _episode_still(
            seasons,
            episodes,
            season_number,
            media.episode_start,
        )
        if options.thumb and still_url:
            specs.append(
                StrmArtifactSpec(
                    kind="thumb",
                    dst_path=str(PurePosixPath(dst).with_suffix("")) + "-thumb.jpg",
                    source_path=media.path,
                    series_id=row.id,
                    media_file_id=media.id,
                    source_url=still_url,
                )
            )

        if options.nfo:
            entries = episode_entries_for_range(
                row,
                seasons,
                episodes,
                media.episode_title_hint,
                season_number,
                media.episode_start if media.episode_start is not None else 1,
                media.episode_end,
            )
            thumb_name = (
                f"{stem}-thumb.jpg"
                if options.thumb and still_url
                else None
            )
            specs.append(
                StrmArtifactSpec(
                    kind="episode_nfo",
                    dst_path=str(PurePosixPath(dst).with_suffix(".nfo")),
                    source_path=media.path,
                    series_id=row.id,
                    media_file_id=media.id,
                    content_text=build_episode_nfo(
                        row, entries, thumb_name=thumb_name
                    ),
                )
            )

    for row in series:
        if row.id not in representative:
            continue
        seasons = seasons_by_series.get(row.id, [])
        episodes = episodes_by_series.get(row.id, [])
        folder = series_folder_dst(config.root_path, library.root_path, row.folder_path)
        if folder is None:
            continue
        owner = representative[row.id]

        def add(
            kind: str,
            dst: str,
            *,
            source_url: str | None = None,
            content_text: str | None = None,
            row: Series = row,
            owner: int = owner,
        ) -> None:
            key = path_key(dst)
            if key in series_specs:
                return
            series_specs[key] = StrmArtifactSpec(
                kind=kind,
                dst_path=dst,
                source_path=None,
                series_id=row.id,
                media_file_id=owner,
                content_text=content_text,
                source_url=source_url,
            )

        if options.nfo:
            add(
                "series_nfo",
                str(PurePosixPath(folder) / "tvshow.nfo"),
                content_text=build_tvshow_nfo(
                    row,
                    seasons,
                    episodes,
                    poster=options.poster and bool(row.poster_url),
                    fanart=options.fanart and bool(row.fanart_url),
                ),
            )
        if options.poster and row.poster_url:
            add(
                "poster",
                str(PurePosixPath(folder) / "poster.jpg"),
                source_url=row.poster_url,
            )
        if options.fanart and row.fanart_url:
            add(
                "fanart",
                str(PurePosixPath(folder) / "fanart.jpg"),
                source_url=row.fanart_url,
            )
        if options.season_poster:
            for season in seasons:
                if not season.poster_url:
                    continue
                season_media = media_by_season.get((row.id, season.season_number))
                season_dir = folder
                if season_media is not None:
                    parent = PurePosixPath(season_media.parent_path)
                    if season_number_from_dir(parent.name) == season.season_number:
                        season_dir = str(
                            PurePosixPath(config.root_path)
                            / relative_inside(
                                library.root_path, season_media.parent_path
                            )
                        )
                add(
                    "season_poster",
                    str(
                        PurePosixPath(season_dir)
                        / f"season{season.season_number:02d}-poster.jpg"
                    ),
                    source_url=season.poster_url,
                )

    specs.extend(series_specs.values())
    return specs


def _episode_still(
    seasons: list[Season],
    episodes: list[Episode],
    season_number: int,
    episode_number: int | None,
) -> str | None:
    if episode_number is None:
        return None
    season_ids = {
        season.id
        for season in seasons
        if season.season_number == season_number
    }
    for episode in episodes:
        if (
            episode.season_id in season_ids
            and episode.episode_number == episode_number
        ):
            return episode.still_url
    return None
