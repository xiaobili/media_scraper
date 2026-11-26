from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WriteOptions:
    nfo: bool = True
    images_enabled: bool = True
    poster: bool = True
    fanart: bool = True
    season_poster: bool = True
    thumb: bool = True


DEFAULT_WRITE_OPTIONS = WriteOptions()


def _bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def resolve_write_options(raw: Mapping[str, object] | None) -> WriteOptions:
    if not isinstance(raw, Mapping):
        return DEFAULT_WRITE_OPTIONS

    images = raw.get("images")
    image_options = images if isinstance(images, Mapping) else {}
    nfo = _bool(raw.get("nfo"))
    enabled = _bool(image_options.get("enabled"))
    poster = _bool(image_options.get("poster"))
    fanart = _bool(image_options.get("fanart"))
    season_poster = _bool(image_options.get("season_poster"))
    thumb = _bool(image_options.get("thumb"))
    return WriteOptions(
        nfo=True if nfo is None else nfo,
        images_enabled=True if enabled is None else enabled,
        poster=True if poster is None else poster,
        fanart=True if fanart is None else fanart,
        season_poster=True if season_poster is None else season_poster,
        thumb=True if thumb is None else thumb,
    )


def compact_write_options(options: WriteOptions) -> dict[str, object]:
    if options == DEFAULT_WRITE_OPTIONS:
        return {}

    compact: dict[str, object] = {}
    if not options.nfo:
        compact["nfo"] = False
    images: dict[str, bool] = {}
    if not options.images_enabled:
        images["enabled"] = False
    if not options.poster:
        images["poster"] = False
    if not options.fanart:
        images["fanart"] = False
    if not options.season_poster:
        images["season_poster"] = False
    if not options.thumb:
        images["thumb"] = False
    if images:
        compact["images"] = images
    return compact


def write_options_payload(options: WriteOptions) -> dict[str, object]:
    return {
        "nfo": options.nfo,
        "images": {
            "enabled": options.images_enabled,
            "poster": options.poster,
            "fanart": options.fanart,
            "season_poster": options.season_poster,
            "thumb": options.thumb,
        },
    }
