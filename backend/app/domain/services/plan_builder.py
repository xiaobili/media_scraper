from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from app.domain.models.library import Library
from app.domain.models.media_file import MediaFile
from app.domain.models.plan import NewPlanItem
from app.domain.models.series import Series
from app.domain.services.media_layout import series_relative_folder
from app.domain.services.template_renderer import choose_template, render_template
from app.domain.values.template import TemplateContext


@dataclass(frozen=True, slots=True)
class PlanEntry:
    series: Series
    media_file: MediaFile
    episode_title: str | None = None
    episode_still_url: str | None = None
    season_poster_url: str | None = None


def build_plan_items(
    library: Library,
    mode: str,
    entries: list[PlanEntry],
) -> list[NewPlanItem]:
    items: list[NewPlanItem] = []
    series_seen: set[int] = set()
    season_seen: set[tuple[int, int]] = set()

    for entry in entries:
        series = entry.series
        media_file = entry.media_file
        multi_episode = (
            media_file.episode_start is not None
            and media_file.episode_end is not None
            and media_file.episode_end > media_file.episode_start
        )
        template = choose_template(
            library.templates,
            mode,
            library.media_type,
            multi_episode=multi_episode,
        )
        title = series.title or series.parsed_title
        season = media_file.season_number if media_file.season_number is not None else 1
        context = TemplateContext(
            title=title,
            original_title=series.original_title,
            year=_year(series),
            season=season,
            episode=media_file.episode_start,
            episode_end=media_file.episode_end,
            episode_title=entry.episode_title,
            quality=media_file.quality,
            source=media_file.source_tag,
            group=media_file.release_group,
            ext=media_file.ext,
        )
        rendered = render_template(template, context)
        if not rendered:
            raise ValueError("命名模板渲染结果为空")
        if mode == "rename_in_place":
            if "/" in rendered:
                raise ValueError("原地重命名模板不能包含目录分隔符")
            target = PurePosixPath(media_file.parent_path) / rendered
        else:
            target = PurePosixPath(library.root_path) / rendered

        sidecars: dict[str, object] = {}
        episode_nfo = target.with_suffix(".nfo")
        sidecars["episode_nfo"] = {
            "dst": str(episode_nfo),
            "season": season,
            "episode_start": media_file.episode_start,
            "episode_end": media_file.episode_end,
        }
        images: list[dict[str, object]] = []
        if entry.episode_still_url:
            images.append(
                {
                    "kind": "thumb",
                    "url": entry.episode_still_url,
                    "dst": str(target.with_suffix("")) + "-thumb.jpg",
                }
            )

        if mode == "archive":
            relative_target = target.relative_to(PurePosixPath(library.root_path)).as_posix()
            series_relative, _special = series_relative_folder(relative_target)
            series_folder = (
                PurePosixPath(library.root_path)
                if series_relative == "."
                else PurePosixPath(library.root_path) / series_relative
            )
        else:
            series_folder = PurePosixPath(series.folder_path)

        series_has_series_dir = str(series_folder) != library.root_path
        if series_has_series_dir and series.id not in series_seen:
            series_seen.add(series.id)
            sidecars["series_nfo"] = {"dst": str(series_folder / "tvshow.nfo")}
            if series.poster_url:
                images.append(
                    {
                        "kind": "poster",
                        "url": series.poster_url,
                        "dst": str(series_folder / "poster.jpg"),
                    }
                )
            if series.fanart_url:
                images.append(
                    {
                        "kind": "fanart",
                        "url": series.fanart_url,
                        "dst": str(series_folder / "fanart.jpg"),
                    }
                )

        season_key = (series.id, season)
        if series_has_series_dir and season_key not in season_seen:
            season_seen.add(season_key)
            if entry.season_poster_url:
                images.append(
                    {
                        "kind": "season_poster",
                        "url": entry.season_poster_url,
                        "dst": str(series_folder / f"season{season:02d}-poster.jpg"),
                    }
                )

        if images:
            sidecars["images"] = images

        items.append(
            NewPlanItem(
                media_file_id=media_file.id,
                action="rename" if mode == "rename_in_place" else "archive",
                src_path=media_file.path,
                dst_path=str(target),
                sidecars=sidecars,
                expected_size_bytes=media_file.size_bytes,
                expected_mtime_ms=media_file.mtime_ms,
            )
        )
    return items


def _year(series: Series) -> int | None:
    if series.parsed_year is not None:
        return series.parsed_year
    if series.premiered_date and len(series.premiered_date) >= 4:
        try:
            return int(series.premiered_date[:4])
        except ValueError:
            return None
    return None
