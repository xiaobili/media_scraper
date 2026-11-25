from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.application.provider_factory import EffectiveProviderSettings


class TmdbSettingsOut(BaseModel):
    api_key_configured: bool
    bearer_token_configured: bool
    base_url: str
    language: str
    fallback_language: str


class BangumiSettingsOut(BaseModel):
    access_token_configured: bool
    user_agent: str
    base_url: str


class ProxySettingsOut(BaseModel):
    http_proxy_configured: bool
    no_proxy: str


class SettingsOut(BaseModel):
    tmdb: TmdbSettingsOut
    bangumi: BangumiSettingsOut
    proxy: ProxySettingsOut

    @classmethod
    def from_effective(cls, config: EffectiveProviderSettings) -> SettingsOut:
        return cls(
            tmdb=TmdbSettingsOut(
                api_key_configured=bool(config.tmdb_api_key),
                bearer_token_configured=bool(config.tmdb_bearer_token),
                base_url=config.tmdb_base_url,
                language=config.tmdb_language,
                fallback_language=config.tmdb_fallback_language,
            ),
            bangumi=BangumiSettingsOut(
                access_token_configured=bool(config.bangumi_access_token),
                user_agent=config.bangumi_user_agent,
                base_url=config.bangumi_base_url,
            ),
            proxy=ProxySettingsOut(
                http_proxy_configured=bool(config.http_proxy),
                no_proxy=config.no_proxy or "",
            ),
        )


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tmdb_api_key: str | None = None
    tmdb_bearer_token: str | None = None
    tmdb_base_url: str | None = None
    tmdb_language: str | None = None
    tmdb_fallback_language: str | None = None
    bangumi_access_token: str | None = None
    bangumi_user_agent: str | None = None
    bangumi_base_url: str | None = None
    http_proxy: str | None = None
    no_proxy: str | None = None
