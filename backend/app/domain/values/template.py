from __future__ import annotations

from dataclasses import dataclass

DEFAULT_TEMPLATES: dict[str, dict[str, str]] = {
    "rename_in_place": {
        "tv": "{title} - S{season:02}E{episode:02} - {episode_title}{ext}",
        "anime": "{title} - S{season:02}E{episode:02} - {episode_title}{ext}",
        "movie": "{title} ({year}){ext}",
    },
    "archive": {
        "tv": (
            "{title} ({year})/Season {season:02}/"
            "{title} - S{season:02}E{episode:02} - {episode_title}{ext}"
        ),
        "anime": (
            "{title} ({year})/Season {season:02}/"
            "{title} - S{season:02}E{episode:02} - {episode_title}{ext}"
        ),
        "movie": "{title} ({year})/{title} ({year}){ext}",
    },
}

MULTI_EPISODE_TEMPLATES: dict[str, str] = {
    "rename_in_place": (
        "{title} - S{season:02}E{episode:02}-E{episode_end:02} - {episode_title}{ext}"
    ),
    "archive": (
        "{title} ({year})/Season {season:02}/"
        "{title} - S{season:02}E{episode:02}-E{episode_end:02} - {episode_title}{ext}"
    ),
}


@dataclass(frozen=True, slots=True)
class TemplateContext:
    title: str
    original_title: str | None = None
    year: int | None = None
    season: int | None = None
    episode: int | None = None
    episode_end: int | None = None
    episode_title: str | None = None
    quality: str | None = None
    source: str | None = None
    group: str | None = None
    ext: str = ""
