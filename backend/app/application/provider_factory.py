from __future__ import annotations

from dataclasses import dataclass

import httpx

from app.adapters.db.repositories.provider_cache import ProviderCacheRepository
from app.adapters.providers.bangumi import BangumiProvider
from app.adapters.providers.base import IntervalRateLimiter
from app.adapters.providers.tmdb import TmdbProvider
from app.application.ports.metadata_provider import MetadataProvider
from app.config import Settings


@dataclass(frozen=True, slots=True)
class EffectiveProviderSettings:
    tmdb_api_key: str | None
    tmdb_bearer_token: str | None
    tmdb_base_url: str
    tmdb_image_base_url: str
    tmdb_language: str
    tmdb_fallback_language: str
    bangumi_base_url: str
    bangumi_user_agent: str
    bangumi_access_token: str | None
    http_proxy: str | None
    no_proxy: str | None

    @classmethod
    def from_settings(cls, settings: Settings) -> EffectiveProviderSettings:
        return cls(
            tmdb_api_key=settings.tmdb_api_key,
            tmdb_bearer_token=settings.tmdb_bearer_token,
            tmdb_base_url=settings.tmdb_base_url,
            tmdb_image_base_url=settings.tmdb_image_base_url,
            tmdb_language=settings.tmdb_language,
            tmdb_fallback_language=settings.tmdb_fallback_language,
            bangumi_base_url=settings.bangumi_base_url,
            bangumi_user_agent=settings.bangumi_user_agent,
            bangumi_access_token=settings.bangumi_access_token,
            http_proxy=settings.http_proxy,
            no_proxy=settings.no_proxy,
        )


class ProviderFactory:
    def __init__(
        self,
        *,
        cache: ProviderCacheRepository,
        timeout_seconds: float,
        search_ttl_seconds: int,
        detail_ttl_seconds: int,
        image_ttl_seconds: int,
    ) -> None:
        self._cache = cache
        self._timeout_seconds = timeout_seconds
        self._search_ttl_seconds = search_ttl_seconds
        self._detail_ttl_seconds = detail_ttl_seconds
        self._image_ttl_seconds = image_ttl_seconds

    def build(
        self, config: EffectiveProviderSettings
    ) -> list[MetadataProvider]:
        client = _build_client(
            config.http_proxy,
            config.no_proxy,
            self._timeout_seconds,
        )
        return [
            TmdbProvider(
                api_key=config.tmdb_api_key,
                bearer_token=config.tmdb_bearer_token,
                base_url=config.tmdb_base_url,
                image_base_url=config.tmdb_image_base_url,
                language=config.tmdb_language,
                fallback_language=config.tmdb_fallback_language,
                timeout_seconds=self._timeout_seconds,
                client=client,
                limiter=IntervalRateLimiter(0.125),
                cache=self._cache,
                search_ttl_seconds=self._search_ttl_seconds,
                detail_ttl_seconds=self._detail_ttl_seconds,
                image_ttl_seconds=self._image_ttl_seconds,
            ),
            BangumiProvider(
                base_url=config.bangumi_base_url,
                user_agent=config.bangumi_user_agent,
                access_token=config.bangumi_access_token,
                timeout_seconds=self._timeout_seconds,
                client=client,
                limiter=IntervalRateLimiter(1.0),
                cache=self._cache,
                search_ttl_seconds=self._search_ttl_seconds,
                detail_ttl_seconds=self._detail_ttl_seconds,
            ),
        ]


def _build_client(
    proxy: str | None,
    no_proxy: str | None,
    timeout_seconds: float,
) -> httpx.Client:
    mounts: dict[str, httpx.HTTPTransport] | None = None
    if no_proxy:
        mounts = {
            f"all://{host.strip()}": httpx.HTTPTransport()
            for host in no_proxy.split(",")
            if host.strip()
        }
    return httpx.Client(
        timeout=timeout_seconds,
        proxy=proxy or None,
        mounts=mounts,
    )
