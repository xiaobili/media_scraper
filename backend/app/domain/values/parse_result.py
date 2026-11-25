from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ParseResult:
    title: str | None = None
    year: int | None = None
    season: int | None = None
    episode_start: int | None = None
    episode_end: int | None = None
    episode_title: str | None = None
    quality: str | None = None
    source: str | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    release_group: str | None = None
    subtitle_language: str | None = None
    version: int | None = None
    is_special: bool = False
    recognized: bool = False
    confidence: float = 0.0
    reason: str | None = None

    @property
    def is_multi_episode(self) -> bool:
        return (
            self.episode_start is not None
            and self.episode_end is not None
            and self.episode_end > self.episode_start
        )
