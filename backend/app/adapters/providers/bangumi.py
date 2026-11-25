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
    Candidate,
    EpisodeMetadata,
    SeasonMetadata,
    SeriesMetadata,
)
from app.errors import ProviderError

logger = logging.getLogger(__name__)


class BangumiProvider:
    key = "bangumi"

    def __init__(
        self,
        *,
        base_url: str,
        user_agent: str,
        access_token: str | None = None,
        timeout_seconds: float = 20.0,
        client: httpx.Client | None = None,
        limiter: IntervalRateLimiter | None = None,
        cache: ProviderCacheRepository | None = None,
        search_ttl_seconds: int = 86_400,
        detail_ttl_seconds: int = 604_800,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._user_agent = user_agent
        self._access_token = access_token
        self._client = client or httpx.Client(timeout=timeout_seconds)
        self._limiter = limiter
        self._cache = cache
        self._search_ttl_seconds = search_ttl_seconds
        self._detail_ttl_seconds = detail_ttl_seconds

    def search(
        self,
        query: str,
        media_type: MediaType,
        year: int | None,
        language: str,
    ) -> list[Candidate]:
        payload = self._request(
            "POST",
            "/search/subjects",
            params={"limit": 10, "offset": 0},
            json_body={
                "keyword": query,
                "sort": "match",
                "filter": {"type": [2]},
            },
            ttl_seconds=self._search_ttl_seconds,
            language=language,
        )
        data = payload.get("data")
        if not isinstance(data, list):
            return []
        candidates: list[Candidate] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            subject_id = _text(item.get("id"))
            name = _text(item.get("name"))
            name_cn = _text(item.get("name_cn"))
            title = name_cn if language.startswith("zh") and name_cn else name
            if not subject_id or not title:
                continue
            raw_images = item.get("images")
            images: dict[str, Any] = raw_images if isinstance(raw_images, dict) else {}
            raw_rating = item.get("rating")
            rating: dict[str, Any] = raw_rating if isinstance(raw_rating, dict) else {}
            candidates.append(
                Candidate(
                    provider=self.key,
                    subject_id=subject_id,
                    media_type=MediaType.ANIME,
                    title=title,
                    original_title=name,
                    year=_year(_text(item.get("date"))),
                    poster_url=_text(images.get("large")),
                    overview=_text(item.get("summary")),
                    total_episodes=_int(item.get("eps")) or _int(item.get("total_episodes")),
                    vote_average=_float(rating.get("score")),
                )
            )
        return candidates

    def get_series(self, subject_id: str, language: str) -> SeriesMetadata:
        detail = self._request(
            "GET",
            f"/subjects/{subject_id}",
            ttl_seconds=self._detail_ttl_seconds,
            language=language,
        )
        main = self._episodes(subject_id, episode_type=0, language=language)
        specials = self._episodes(subject_id, episode_type=1, language=language)

        seasons: list[SeasonMetadata] = []
        if main:
            seasons.append(
                SeasonMetadata(
                    season_number=1,
                    name="Season 1",
                    episodes=tuple(main),
                    poster_url=_subject_image(detail, "large"),
                )
            )
        if specials:
            seasons.append(
                SeasonMetadata(
                    season_number=0,
                    name="Specials",
                    episodes=tuple(specials),
                )
            )

        raw_images = detail.get("images")
        images: dict[str, Any] = raw_images if isinstance(raw_images, dict) else {}
        raw_rating = detail.get("rating")
        rating: dict[str, Any] = raw_rating if isinstance(raw_rating, dict) else {}
        raw_tags = detail.get("tags")
        tags: list[Any] = raw_tags if isinstance(raw_tags, list) else []
        genres = [
            _text(tag.get("name"))
            for tag in tags
            if isinstance(tag, dict)
        ]
        name = _text(detail.get("name")) or ""
        name_cn = _text(detail.get("name_cn"))
        title = name_cn if language.startswith("zh") and name_cn else name
        return SeriesMetadata(
            provider=self.key,
            subject_id=subject_id,
            media_type=MediaType.ANIME,
            title=title or name,
            original_title=name,
            overview=_text(detail.get("summary")),
            premiered_date=_text(detail.get("date")),
            status=None,
            rating=_float(rating.get("score")),
            votes=_int(rating.get("total")),
            genres=tuple(genre for genre in genres if genre),
            studios=(),
            external_ids={"bangumi": subject_id},
            poster_url=_text(images.get("large")),
            fanart_url=None,
            total_seasons=1 if main else None,
            total_episodes=_int(detail.get("eps")) or len(main) or None,
            actors=(),
            seasons=tuple(seasons),
        )

    def _episodes(
        self, subject_id: str, episode_type: int, language: str
    ) -> list[EpisodeMetadata]:
        episodes: list[EpisodeMetadata] = []
        offset = 0
        limit = 200
        while True:
            payload = self._request(
                "GET",
                "/episodes",
                params={
                    "subject_id": subject_id,
                    "type": episode_type,
                    "limit": limit,
                    "offset": offset,
                },
                ttl_seconds=self._detail_ttl_seconds,
                language=language,
            )
            data = payload.get("data")
            if not isinstance(data, list):
                break
            for index, item in enumerate(data):
                if not isinstance(item, dict):
                    continue
                number = _int(item.get("ep")) or _int(item.get("sort")) or index + 1
                name = _text(item.get("name"))
                name_cn = _text(item.get("name_cn"))
                title = name_cn if language.startswith("zh") and name_cn else name
                duration_seconds = _int(item.get("duration_seconds"))
                episodes.append(
                    EpisodeMetadata(
                        season_number=1 if episode_type == 0 else 0,
                        episode_number=max(number, 0),
                        provider_episode_id=_text(item.get("id")),
                        title=title,
                        overview=_text(item.get("desc")),
                        air_date=_text(item.get("airdate")),
                        runtime_minutes=(
                            max(duration_seconds // 60, 0)
                            if duration_seconds is not None
                            else None
                        ),
                    )
                )
            total = _int(payload.get("total")) or 0
            offset += len(data)
            if offset >= total or not data:
                break
        episodes.sort(key=lambda episode: episode.episode_number)
        return episodes

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, HttpParam] | None = None,
        json_body: dict[str, object] | None = None,
        ttl_seconds: int = 0,
        language: str = "raw",
    ) -> dict[str, Any]:
        if not self._user_agent:
            raise ProviderError("Bangumi 必须配置 User-Agent")
        cache_key = (
            f"{method}:{path}?"
            f"{json.dumps(params, sort_keys=True, default=str)}#"
            f"{json.dumps(json_body, sort_keys=True, default=str)}"
        )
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
        headers = {"User-Agent": self._user_agent}
        if self._access_token:
            headers["Authorization"] = f"Bearer {self._access_token}"
        url = f"{self._base_url}{path}"
        for attempt in range(3):
            try:
                response = self._client.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    headers=headers,
                )
            except httpx.HTTPError as exc:
                raise ProviderError(f"Bangumi 网络请求失败: {exc}") from exc
            if (
                response.status_code == 429 or 500 <= response.status_code < 600
            ) and attempt < 2:
                time.sleep(retry_delay(attempt))
                continue
            if response.status_code >= 400:
                raise ProviderError(
                    f"Bangumi 请求失败 ({response.status_code}): {response.text[:200]}"
                )
            try:
                payload = cast(dict[str, Any], response.json())
            except ValueError as exc:
                raise ProviderError("Bangumi 返回了非 JSON 响应") from exc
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
        raise ProviderError("Bangumi 请求失败")


def _subject_image(detail: dict[str, Any], size: str) -> str | None:
    images = detail.get("images")
    if not isinstance(images, dict):
        return None
    return _text(images.get(size))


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
