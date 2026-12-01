from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

_STRM_MODES = {"local_mirror", "openlist_mirror"}


@dataclass(frozen=True, slots=True)
class StrmWriteOptions:
    nfo: bool = True
    poster: bool = True
    fanart: bool = False
    season_poster: bool = False
    thumb: bool = False


DEFAULT_STRM_WRITE_OPTIONS = StrmWriteOptions()


@dataclass(frozen=True, slots=True)
class StrmMirrorConfig:
    mode: str
    endpoint_id: int
    root_path: str
    write_options: StrmWriteOptions = DEFAULT_STRM_WRITE_OPTIONS


def _bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _enabled(value: object, default: bool) -> bool:
    parsed = _bool(value)
    return default if parsed is None else parsed


def resolve_strm_write_options(
    raw: Mapping[str, object] | None,
) -> StrmWriteOptions:
    if not isinstance(raw, Mapping):
        return DEFAULT_STRM_WRITE_OPTIONS
    return StrmWriteOptions(
        nfo=_enabled(raw.get("nfo"), True),
        poster=_enabled(raw.get("poster"), True),
        fanart=_enabled(raw.get("fanart"), False),
        season_poster=_enabled(raw.get("season_poster"), False),
        thumb=_enabled(raw.get("thumb"), False),
    )


def compact_strm_write_options(options: StrmWriteOptions) -> dict[str, object]:
    compact: dict[str, object] = {}
    if not options.nfo:
        compact["nfo"] = False
    if not options.poster:
        compact["poster"] = False
    if options.fanart:
        compact["fanart"] = True
    if options.season_poster:
        compact["season_poster"] = True
    if options.thumb:
        compact["thumb"] = True
    return compact


def strm_write_options_payload(options: StrmWriteOptions) -> dict[str, object]:
    return {
        "nfo": options.nfo,
        "poster": options.poster,
        "fanart": options.fanart,
        "season_poster": options.season_poster,
        "thumb": options.thumb,
    }


def resolve_strm_mirror_config(
    raw: Mapping[str, object] | None,
) -> StrmMirrorConfig | None:
    if not isinstance(raw, Mapping) or not raw:
        return None
    mode = raw.get("mode")
    if mode not in _STRM_MODES:
        raise ValueError("mode 必须是 local_mirror 或 openlist_mirror")
    endpoint_id = raw.get("endpoint_id")
    if isinstance(endpoint_id, bool) or not isinstance(endpoint_id, int) or endpoint_id <= 0:
        raise ValueError("endpoint_id 必须是正整数")
    root_path = raw.get("root_path")
    if not isinstance(root_path, str) or not root_path.startswith("/"):
        raise ValueError("root_path 必须是以 / 开头的绝对路径")
    write_raw = raw.get("write_options")
    write_options = resolve_strm_write_options(
        write_raw if isinstance(write_raw, Mapping) else None
    )
    return StrmMirrorConfig(
        mode=mode,
        endpoint_id=endpoint_id,
        root_path=root_path,
        write_options=write_options,
    )


def compact_strm_mirror_config(config: StrmMirrorConfig | None) -> dict[str, object]:
    if config is None:
        return {}
    return {
        "mode": config.mode,
        "endpoint_id": config.endpoint_id,
        "root_path": config.root_path,
        "write_options": strm_write_options_payload(config.write_options),
    }
