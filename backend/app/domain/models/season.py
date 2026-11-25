from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Season:
    id: int
    series_id: int
    season_number: int
    provider_season_id: str | None
    name: str | None
    overview: str | None
    air_date: str | None
    poster_url: str | None
    episode_count: int | None
    created_at_ms: int
    updated_at_ms: int
