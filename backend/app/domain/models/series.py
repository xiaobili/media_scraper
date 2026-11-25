from __future__ import annotations

from dataclasses import dataclass

from app.domain.values.media_type import MediaType
from app.domain.values.metadata import Actor


@dataclass(frozen=True, slots=True)
class Series:
    id: int
    library_id: int
    folder_path: str
    parsed_title: str
    parsed_year: int | None
    media_type: MediaType
    provider: str | None
    provider_subject_id: str | None
    match_state: str
    confidence: float | None
    title: str | None
    original_title: str | None
    overview: str | None
    premiered_date: str | None
    status: str | None
    rating: float | None
    votes: int | None
    genres: list[str]
    studios: list[str]
    actors: list[Actor]
    external_ids: dict[str, object]
    poster_url: str | None
    fanart_url: str | None
    total_seasons: int | None
    total_episodes: int | None
    last_scraped_at_ms: int | None
    created_at_ms: int
    updated_at_ms: int
