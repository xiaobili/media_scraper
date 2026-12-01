from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

from app.domain.models.episode import Episode
from app.domain.models.season import Season
from app.domain.models.series import Series


@dataclass(frozen=True, slots=True)
class EpisodeNfoEntry:
    season_number: int
    episode_number: int
    title: str | None = None
    overview: str | None = None
    air_date: str | None = None
    runtime_minutes: int | None = None
    rating: float | None = None
    still_url: str | None = None


def build_tvshow_nfo(
    series: Series,
    seasons: list[Season],
    episodes: list[Episode],
    *,
    poster: bool = True,
    fanart: bool = True,
) -> str:
    root = ET.Element("tvshow")
    title = series.title or series.parsed_title
    _text(root, "title", title)
    _text(root, "originaltitle", series.original_title)
    _text(root, "sorttitle", title)
    _text(root, "plot", series.overview)
    _text(root, "outline", series.overview)
    _text(root, "year", _year(series))
    _text(root, "premiered", series.premiered_date)
    _text(root, "status", series.status)
    for genre in series.genres:
        _text(root, "genre", genre)
    for studio in series.studios:
        _text(root, "studio", studio)
    _text(root, "rating", _format_rating(series.rating))
    _text(root, "votes", str(series.votes) if series.votes is not None else None)
    _unique_ids(root, series)
    for actor in series.actors:
        actor_node = ET.SubElement(root, "actor")
        _text(actor_node, "name", actor.name)
        _text(actor_node, "role", actor.role)
        if actor.order is not None:
            _text(actor_node, "order", str(actor.order))
        _text(actor_node, "thumb", actor.thumb_url)
    if poster:
        _text(root, "thumb", "poster.jpg")
    if fanart:
        fanart_node = ET.SubElement(root, "fanart")
        _text(fanart_node, "thumb", "fanart.jpg")
    _text(
        root,
        "season",
        str(series.total_seasons if series.total_seasons is not None else len(seasons)),
    )
    _text(
        root,
        "episode",
        str(series.total_episodes if series.total_episodes is not None else len(episodes)),
    )
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode")


def build_episode_nfo(
    series: Series,
    entries: list[EpisodeNfoEntry],
    *,
    thumb_name: str | None = None,
) -> str:
    blocks: list[str] = []
    show_title = series.title or series.parsed_title
    for entry in entries:
        root = ET.Element("episodedetails")
        _text(root, "title", entry.title or f"第{entry.episode_number}集")
        _text(root, "showtitle", show_title)
        _text(root, "season", str(entry.season_number))
        _text(root, "episode", str(entry.episode_number))
        _text(root, "plot", entry.overview)
        _text(root, "aired", entry.air_date)
        _text(
            root,
            "runtime",
            str(entry.runtime_minutes) if entry.runtime_minutes is not None else None,
        )
        _text(root, "rating", _format_rating(entry.rating))
        _text(root, "thumb", thumb_name if thumb_name is not None else entry.still_url)
        _unique_ids(root, series)
        ET.indent(root, space="  ")
        blocks.append(ET.tostring(root, encoding="unicode"))
    return "\n".join(blocks)


def episode_entries_for_range(
    series: Series,
    seasons: list[Season],
    episodes: list[Episode],
    hint: str | None,
    season_number: int,
    episode_start: int,
    episode_end: int | None,
) -> list[EpisodeNfoEntry]:
    end = episode_end if episode_end is not None else episode_start
    season_ids = {season.id: season.season_number for season in seasons}
    by_number = {
        episode.episode_number: episode
        for episode in episodes
        if season_ids.get(episode.season_id) == season_number
    }
    entries: list[EpisodeNfoEntry] = []
    for number in range(episode_start, end + 1):
        episode = by_number.get(number)
        entries.append(
            EpisodeNfoEntry(
                season_number=season_number,
                episode_number=number,
                title=episode.title if episode else (hint if number == episode_start else None),
                overview=episode.overview if episode else None,
                air_date=episode.air_date if episode else None,
                runtime_minutes=episode.runtime_minutes if episode else None,
                rating=episode.rating if episode else None,
                still_url=episode.still_url if episode else None,
            )
        )
    return entries


def _unique_ids(root: ET.Element, series: Series) -> None:
    if series.provider and series.provider_subject_id:
        node = ET.SubElement(root, "uniqueid", {"type": series.provider, "default": "true"})
        node.text = series.provider_subject_id
    for key, value in series.external_ids.items():
        if key == series.provider or value is None:
            continue
        node = ET.SubElement(root, "uniqueid", {"type": str(key), "default": "false"})
        node.text = str(value)


def _text(parent: ET.Element, tag: str, value: str | None) -> None:
    if value is None or value == "":
        return
    node = ET.SubElement(parent, tag)
    node.text = value


def _year(series: Series) -> str | None:
    if series.parsed_year is not None:
        return str(series.parsed_year)
    if series.premiered_date and len(series.premiered_date) >= 4:
        return series.premiered_date[:4]
    return None


def _format_rating(value: float | None) -> str | None:
    if value is None:
        return None
    return f"{value:.1f}"
