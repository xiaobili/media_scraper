from __future__ import annotations

from typing import cast

from pydantic import BaseModel, Field

from app.api.schemas.enums import MediaTypeValue, ProviderKey, SeriesState
from app.application.dto import MatchSummary, ScoredCandidate, ScrapeSummary
from app.domain.models.episode import Episode
from app.domain.models.media_file import MediaFile
from app.domain.models.season import Season
from app.domain.models.series import Series


class EpisodeOut(BaseModel):
    id: int
    season_id: int
    episode_number: int
    title: str | None
    overview: str | None
    air_date: str | None
    runtime_minutes: int | None
    still_url: str | None
    rating: float | None

    @classmethod
    def from_domain(cls, episode: Episode) -> EpisodeOut:
        return cls(
            id=episode.id,
            season_id=episode.season_id,
            episode_number=episode.episode_number,
            title=episode.title,
            overview=episode.overview,
            air_date=episode.air_date,
            runtime_minutes=episode.runtime_minutes,
            still_url=episode.still_url,
            rating=episode.rating,
        )


class MediaFileOut(BaseModel):
    id: int
    series_id: int | None
    library_id: int
    endpoint_id: int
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

    @classmethod
    def from_domain(cls, media_file: MediaFile) -> MediaFileOut:
        return cls(
            id=media_file.id,
            series_id=media_file.series_id,
            library_id=media_file.library_id,
            endpoint_id=media_file.endpoint_id,
            path=media_file.path,
            parent_path=media_file.parent_path,
            name=media_file.name,
            ext=media_file.ext,
            size_bytes=media_file.size_bytes,
            mtime_ms=media_file.mtime_ms,
            season_number=media_file.season_number,
            episode_start=media_file.episode_start,
            episode_end=media_file.episode_end,
            episode_title_hint=media_file.episode_title_hint,
            quality=media_file.quality,
            source_tag=media_file.source_tag,
            video_codec=media_file.video_codec,
            audio_codec=media_file.audio_codec,
            release_group=media_file.release_group,
            subtitle_language=media_file.subtitle_language,
            version=media_file.version,
            parse_state=media_file.parse_state,
            parse_confidence=media_file.parse_confidence,
            index_state=media_file.index_state,
        )


class SeasonOut(BaseModel):
    id: int
    season_number: int
    name: str | None
    overview: str | None
    air_date: str | None
    poster_url: str | None
    episode_count: int | None
    episodes: list[EpisodeOut] = Field(default_factory=list)

    @classmethod
    def from_domain(cls, season: Season, episodes: list[Episode]) -> SeasonOut:
        return cls(
            id=season.id,
            season_number=season.season_number,
            name=season.name,
            overview=season.overview,
            air_date=season.air_date,
            poster_url=season.poster_url,
            episode_count=season.episode_count,
            episodes=[EpisodeOut.from_domain(episode) for episode in episodes],
        )


class SeriesOut(BaseModel):
    id: int
    library_id: int
    folder_path: str
    parsed_title: str
    parsed_year: int | None
    media_type: MediaTypeValue
    provider: ProviderKey | None
    provider_subject_id: str | None
    match_state: SeriesState
    confidence: float | None
    locked: bool
    title: str | None
    original_title: str | None
    overview: str | None
    premiered_date: str | None
    status: str | None
    rating: float | None
    votes: int | None
    genres: list[str]
    studios: list[str]
    external_ids: dict[str, object]
    poster_url: str | None
    fanart_url: str | None
    total_seasons: int | None
    total_episodes: int | None
    last_scraped_at_ms: int | None
    seasons: list[SeasonOut] = Field(default_factory=list)

    @classmethod
    def from_domain(
        cls, series: Series, seasons: list[SeasonOut] | None = None
    ) -> SeriesOut:
        return cls(
            id=series.id,
            library_id=series.library_id,
            folder_path=series.folder_path,
            parsed_title=series.parsed_title,
            parsed_year=series.parsed_year,
            media_type=cast(MediaTypeValue, str(series.media_type)),
            provider=cast(ProviderKey | None, series.provider),
            provider_subject_id=series.provider_subject_id,
            match_state=cast(SeriesState, series.match_state),
            confidence=series.confidence,
            locked=series.match_state == "locked",
            title=series.title,
            original_title=series.original_title,
            overview=series.overview,
            premiered_date=series.premiered_date,
            status=series.status,
            rating=series.rating,
            votes=series.votes,
            genres=series.genres,
            studios=series.studios,
            external_ids=series.external_ids,
            poster_url=series.poster_url,
            fanart_url=series.fanart_url,
            total_seasons=series.total_seasons,
            total_episodes=series.total_episodes,
            last_scraped_at_ms=series.last_scraped_at_ms,
            seasons=seasons or [],
        )


class CandidateOut(BaseModel):
    provider: ProviderKey
    subject_id: str
    media_type: MediaTypeValue
    title: str
    original_title: str | None
    year: int | None
    poster_url: str | None
    overview: str | None
    total_episodes: int | None
    popularity: float | None
    vote_average: float | None
    confidence: float

    @classmethod
    def from_scored(cls, scored: ScoredCandidate) -> CandidateOut:
        candidate = scored.candidate
        return cls(
            provider=cast(ProviderKey, candidate.provider),
            subject_id=candidate.subject_id,
            media_type=cast(MediaTypeValue, str(candidate.media_type)),
            title=candidate.title,
            original_title=candidate.original_title,
            year=candidate.year,
            poster_url=candidate.poster_url,
            overview=candidate.overview,
            total_episodes=candidate.total_episodes,
            popularity=candidate.popularity,
            vote_average=candidate.vote_average,
            confidence=scored.confidence,
        )


class MatchRequest(BaseModel):
    provider: ProviderKey
    subject_id: str
    lock: bool = True


class MatchSummaryOut(BaseModel):
    matched: int
    low_confidence: int
    unmatched: int

    @classmethod
    def from_summary(cls, summary: MatchSummary) -> MatchSummaryOut:
        return cls(
            matched=summary.matched,
            low_confidence=summary.low_confidence,
            unmatched=summary.unmatched,
        )


class ScrapeRequest(BaseModel):
    language: str | None = None


class ScrapeSummaryOut(BaseModel):
    provider: ProviderKey
    subject_id: str
    seasons: int
    episodes: int

    @classmethod
    def from_summary(cls, summary: ScrapeSummary) -> ScrapeSummaryOut:
        return cls(
            provider=cast(ProviderKey, summary.provider),
            subject_id=summary.subject_id,
            seasons=summary.seasons,
            episodes=summary.episodes,
        )
