from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.values.media_type import MediaType


@dataclass(frozen=True, slots=True)
class Actor:
    name: str
    role: str | None = None
    thumb_url: str | None = None
    order: int | None = None


@dataclass(frozen=True, slots=True)
class EpisodeMetadata:
    season_number: int
    episode_number: int
    provider_episode_id: str | None = None
    title: str | None = None
    overview: str | None = None
    air_date: str | None = None
    runtime_minutes: int | None = None
    still_url: str | None = None
    rating: float | None = None


@dataclass(frozen=True, slots=True)
class SeasonMetadata:
    season_number: int
    provider_season_id: str | None = None
    name: str | None = None
    overview: str | None = None
    air_date: str | None = None
    poster_url: str | None = None
    episodes: tuple[EpisodeMetadata, ...] = ()


@dataclass(frozen=True, slots=True)
class SeriesMetadata:
    provider: str
    subject_id: str
    media_type: MediaType
    title: str
    original_title: str | None = None
    overview: str | None = None
    premiered_date: str | None = None
    status: str | None = None
    rating: float | None = None
    votes: int | None = None
    genres: tuple[str, ...] = ()
    studios: tuple[str, ...] = ()
    external_ids: dict[str, object] = field(default_factory=dict)
    poster_url: str | None = None
    fanart_url: str | None = None
    total_seasons: int | None = None
    total_episodes: int | None = None
    actors: tuple[Actor, ...] = ()
    seasons: tuple[SeasonMetadata, ...] = ()


@dataclass(frozen=True, slots=True)
class Candidate:
    provider: str
    subject_id: str
    media_type: MediaType
    title: str
    original_title: str | None = None
    year: int | None = None
    poster_url: str | None = None
    overview: str | None = None
    total_episodes: int | None = None
    popularity: float | None = None
    vote_average: float | None = None
