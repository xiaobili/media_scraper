from __future__ import annotations

import json
import logging
import time
from typing import Any, cast

import httpx

from app.adapters.db.repositories.provider_cache import ProviderCacheRepository
from app.adapters.providers.base import HttpParam, IntervalRateLimiter, retry_delay
from app.clock import now_ms
from app.domain.values.media_type import MediaType
from app.domain.values.metadata import (
    Actor,
    Candidate,
    EpisodeMetadata,
    SeasonMetadata,
    SeriesMetadata,
)
from app.errors import ProviderError

logger = logging.getLogger(__name__)


class TmdbProvider:
    key = "tmdb"

    def __init__(
        self,
        *,
        api_key: str | None,
        bearer_token: str | None,
        base_url: str,
        image_base_url: str,
        language: str,
        fallback_language: str,
        timeout_seconds: float = 20.0,
        client: httpx.Client | None = None,
        limiter: IntervalRateLimiter | None = None,
        cache: ProviderCacheRepository | None = None,
        search_ttl_seconds: int = 86_400,
        detail_ttl_seconds: int = 604_800,
        image_ttl_seconds: int = 2_592_000,
    ) -> None:
        self._api_key = api_key
        self._bearer_token = bearer_token
        self._base_url = base_url.rstrip("/")
        self._image_base_url = image_base_url.rstrip("/")
        self._language = language
        self._fallback_language = fallback_language
        self._client = client or httpx.Client(timeout=timeout_seconds)
        self._limiter = limiter
        self._cache = cache
        self._search_ttl_seconds = search_ttl_seconds
        self._detail_ttl_seconds = detail_ttl_seconds
        self._image_ttl_seconds = image_ttl_seconds

    def search(
        self,
        query: str,
        media_type: MediaType,
        year: int | None,
        language: str,
    ) -> list[Candidate]:
        path = "/search/movie" if media_type == MediaType.MOVIE else "/search/tv"
        params: dict[str, HttpParam] = {
            "query": query,
            "language": language,
            "include_adult": "false",
        }
        if year is not None:
            params["year" if media_type == MediaType.MOVIE else "first_air_date_year"] = year
        payload = self._get(
            path, params, ttl_seconds=self._search_ttl_seconds
        )
        results = payload.get("results", [])
        if not isinstance(results, list):
            return []
        candidates: list[Candidate] = []
        for item in results:
            if not isinstance(item, dict):
                continue
            if media_type == MediaType.MOVIE:
                title = _text(item.get("title"))
                original = _text(item.get("original_title"))
                date = _text(item.get("release_date"))
            else:
                title = _text(item.get("name"))
                original = _text(item.get("original_name"))
                date = _text(item.get("first_air_date"))
            if not title:
                continue
            candidates.append(
                Candidate(
                    provider=self.key,
                    subject_id=str(item.get("id")),
                    media_type=media_type,
                    title=title,
                    original_title=original,
                    year=_year(date),
                    poster_url=self._image(_text(item.get("poster_path")), "w500"),
                    overview=_text(item.get("overview")),
                    popularity=_float(item.get("popularity")),
                    vote_average=_float(item.get("vote_average")),
                )
            )
        return candidates

    def get_series(self, subject_id: str, language: str) -> SeriesMetadata:
        detail = self._get(
            f"/tv/{subject_id}",
            {
                "language": language,
                "append_to_response": "external_ids,alternative_titles",
            },
            ttl_seconds=self._detail_ttl_seconds,
        )
        fallback: dict[str, Any] | None = None
        if not detail.get("overview") and self._fallback_language != language:
            fallback = self._get(
                f"/tv/{subject_id}",
                {
                    "language": self._fallback_language,
                    "append_to_response": "external_ids,alternative_titles",
                },
                ttl_seconds=self._detail_ttl_seconds,
            )

        title = _text(detail.get("name")) or _text((fallback or {}).get("name")) or ""
        overview = _text(detail.get("overview")) or _text((fallback or {}).get("overview"))
        seasons = self._get_seasons(subject_id, detail, language)
        actors = self._get_actors(subject_id, language)
        external_ids = detail.get("external_ids")
        external: dict[str, object] = {"tmdb": subject_id}
        if isinstance(external_ids, dict):
            imdb_id = _text(external_ids.get("imdb_id"))
            if imdb_id:
                external["imdb"] = imdb_id

        genres = [
            _text(genre.get("name"))
            for genre in detail.get("genres", [])
            if isinstance(genre, dict)
        ]
        studios = [
            _text(network.get("name"))
            for network in detail.get("networks", [])
            if isinstance(network, dict)
        ]
        return SeriesMetadata(
            provider=self.key,
            subject_id=subject_id,
            media_type=MediaType.TV,
            title=title,
            original_title=_text(detail.get("original_name")),
            overview=overview,
            premiered_date=_text(detail.get("first_air_date")),
            status=_text(detail.get("status")),
            rating=_float(detail.get("vote_average")),
            votes=_int(detail.get("vote_count")),
            genres=tuple(genre for genre in genres if genre),
            studios=tuple(studio for studio in studios if studio),
            external_ids=external,
            poster_url=self._image(_text(detail.get("poster_path")), "w500"),
            fanart_url=self._image(_text(detail.get("backdrop_path")), "w1280"),
            total_seasons=_int(detail.get("number_of_seasons")),
            total_episodes=_int(detail.get("number_of_episodes")),
            actors=tuple(actors),
            seasons=tuple(seasons),
        )

    def _get_seasons(
        self, subject_id: str, detail: dict[str, Any], language: str
    ) -> list[SeasonMetadata]:
        raw_seasons = detail.get("seasons")
        if not isinstance(raw_seasons, list):
            return []
        seasons: list[SeasonMetadata] = []
        for raw in raw_seasons:
            if not isinstance(raw, dict):
                continue
            season_number = _int(raw.get("season_number"))
            if season_number is None:
                continue
            episodes: list[EpisodeMetadata] = []
            try:
                season_detail = self._get(
                    f"/tv/{subject_id}/season/{season_number}",
                    {"language": language},
                    ttl_seconds=self._detail_ttl_seconds,
                )
            except ProviderError:
                season_detail = {}
            raw_episodes = season_detail.get("episodes")
            if isinstance(raw_episodes, list):
                for episode in raw_episodes:
                    if not isinstance(episode, dict):
                        continue
                    episode_number = _int(episode.get("episode_number"))
                    if episode_number is None:
                        continue
                    episodes.append(
                        EpisodeMetadata(
                            season_number=season_number,
                            episode_number=episode_number,
                            provider_episode_id=_text(episode.get("id")),
                            title=_text(episode.get("name")),
                            overview=_text(episode.get("overview")),
                            air_date=_text(episode.get("air_date")),
                            runtime_minutes=_int(episode.get("runtime")),
                            still_url=self._image(_text(episode.get("still_path")), "w300"),
                            rating=_float(episode.get("vote_average")),
                        )
                    )
            episodes.sort(key=lambda item: item.episode_number)
            seasons.append(
                SeasonMetadata(
                    season_number=season_number,
                    provider_season_id=_text(raw.get("id")),
                    name=_text(raw.get("name")),
                    overview=_text(raw.get("overview")),
                    air_date=_text(raw.get("air_date")),
                    poster_url=self._image(_text(raw.get("poster_path")), "w500"),
                    episodes=tuple(episodes),
                )
            )
        seasons.sort(key=lambda item: item.season_number)
        return seasons

    def _get_actors(self, subject_id: str, language: str) -> list[Actor]:
        try:
            payload = self._get(
                f"/tv/{subject_id}/aggregate_credits",
                {"language": language},
                ttl_seconds=self._detail_ttl_seconds,
            )
        except ProviderError:
            return []
        cast = payload.get("cast")
        if not isinstance(cast, list):
            return []
        actors: list[Actor] = []
        for index, item in enumerate(cast[:15]):
            if not isinstance(item, dict):
                continue
            name = _text(item.get("name"))
            if not name:
                continue
            roles = item.get("roles")
            role = None
            if isinstance(roles, list) and roles and isinstance(roles[0], dict):
                role = _text(roles[0].get("character"))
            actors.append(
                Actor(
                    name=name,
                    role=role,
                    thumb_url=self._image(_text(item.get("profile_path")), "w185"),
                    order=_int(item.get("order")) or index,
                )
            )
        return actors

    def _get(
        self,
        path: str,
        params: dict[str, HttpParam],
        ttl_seconds: int = 0,
    ) -> dict[str, Any]:
        if not self._api_key and not self._bearer_token:
            raise ProviderError("TMDB 未配置 API Key 或 Bearer Token")
        language = str(params.get("language") or self._language)
        cache_key = f"{path}?{json.dumps(params, sort_keys=True, default=str)}"
        if self._cache is not None and ttl_seconds > 0:
            try:
                cached = self._cache.get(
                    provider=self.key,
                    cache_key=cache_key,
                    language=language,
                    now_ms=now_ms(),
                )
                if cached is not None:
                    return cached
            except Exception:
                logger.warning("provider cache read failed", exc_info=True)
        if self._limiter is not None:
            self._limiter.wait()
        headers = {}
        request_params = dict(params)
        if self._bearer_token:
            headers["Authorization"] = f"Bearer {self._bearer_token}"
        else:
            request_params["api_key"] = self._api_key or ""

        url = f"{self._base_url}{path}"
        for attempt in range(3):
            try:
                response = self._client.get(
                    url, params=request_params, headers=headers
                )
            except httpx.HTTPError as exc:
                raise ProviderError(f"TMDB 网络请求失败: {exc}") from exc
            if (
                response.status_code == 429 or 500 <= response.status_code < 600
            ) and attempt < 2:
                time.sleep(retry_delay(attempt))
                continue
            if response.status_code >= 400:
                raise ProviderError(
                    f"TMDB 请求失败 ({response.status_code}): {response.text[:200]}"
                )
            try:
                payload = cast(dict[str, Any], response.json())
            except ValueError as exc:
                raise ProviderError("TMDB 返回了非 JSON 响应") from exc
            if self._cache is not None and ttl_seconds > 0:
                try:
                    self._cache.set(
                        provider=self.key,
                        cache_key=cache_key,
                        language=language,
                        payload=payload,
                        ttl_seconds=ttl_seconds,
                        now_ms=now_ms(),
                    )
                except Exception:
                    logger.warning("provider cache write failed", exc_info=True)
            return payload
        raise ProviderError("TMDB 请求失败")

    def _image(self, path: str | None, size: str) -> str | None:
        if not path:
            return None
        return f"{self._image_base_url}/{size}/{path.lstrip('/')}"


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _year(date: str | None) -> int | None:
    if not date or len(date) < 4:
        return None
    try:
        return int(date[:4])
    except ValueError:
        return None
