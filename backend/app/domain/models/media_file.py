from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MediaFile:
    id: int
    library_id: int
    endpoint_id: int
    series_id: int | None
    path: str
    parent_path: str
    name: str
    ext: str
    size_bytes: int
    mtime_ms: int
    season_number: int | None
    episode_start: int | None
    episode_end: int | None
    episode_title_hint: str | None
    quality: str | None
    source_tag: str | None
    video_codec: str | None
    audio_codec: str | None
    release_group: str | None
    subtitle_language: str | None
    version: int | None
    parse_state: str
    parse_confidence: float | None
    index_state: str
    last_scan_task_id: int | None
    created_at_ms: int
    updated_at_ms: int
