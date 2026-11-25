from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Episode:
    id: int
    season_id: int
    episode_number: int
    provider_episode_id: str | None
    title: str | None
    overview: str | None
    air_date: str | None
    runtime_minutes: int | None
    still_url: str | None
    rating: float | None
    created_at_ms: int
    updated_at_ms: int
