from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import asdict
from urllib.parse import urlparse

from sqlalchemy.exc import OperationalError

from app.adapters.db.repositories.settings import SettingsRepository
from app.application.provider_factory import (
    EffectiveProviderSettings,
    ProviderFactory,
)
from app.application.provider_registry import ProviderRegistry
from app.clock import now_ms
from app.config import Settings
from app.errors import ValidationError

logger = logging.getLogger(__name__)

_SECRET_FIELDS = {
    "tmdb_api_key",
    "tmdb_bearer_token",
    "bangumi_access_token",
    "http_proxy",
}
_URL_FIELDS = {
    "tmdb_base_url": "TMDB Base URL",
    "bangumi_base_url": "Bangumi Base URL",
    "http_proxy": "HTTP 代理",
}


class SettingsService:
    def __init__(
        self,
        *,
        repository: SettingsRepository,
        defaults: Settings,
        factory: ProviderFactory,
        registry: ProviderRegistry,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._repository = repository
        self._defaults = EffectiveProviderSettings.from_settings(defaults)
        self._factory = factory
        self._registry = registry
        self._clock = clock

    def effective(self) -> EffectiveProviderSettings:
        try:
            overrides = self._repository.get_all()
        except OperationalError:
            overrides = {}
        values = asdict(self._defaults)
        for key, value in overrides.items():
            if key in values and value:
                values[key] = value
        return EffectiveProviderSettings(**values)

    def update(self, **changes: str | None) -> EffectiveProviderSettings:
        proposed_values = asdict(self.effective())
        deletes: list[str] = []
        writes: dict[str, tuple[str, bool]] = {}

        for field, value in changes.items():
            if field not in proposed_values:
                raise ValidationError(f"未知的设置项: {field}")
            if field == "bangumi_user_agent" and value is not None and not value.strip():
                raise ValidationError("Bangumi User-Agent 不能为空")
            fallback = getattr(self._defaults, field)
            if value is None or value == "":
                proposed_values[field] = fallback
                deletes.append(field)
            else:
                proposed_values[field] = value
                writes[field] = (value, field in _SECRET_FIELDS)

        proposed = EffectiveProviderSettings(**proposed_values)
        self._validate(proposed)
        try:
            providers = self._factory.build(proposed)
        except Exception as exc:
            raise ValidationError(f"元数据源配置无效: {exc}") from exc

        self._repository.apply(
            values=writes,
            deletes=deletes,
            now_ms=self._clock(),
        )
        for provider in providers:
            self._registry.register(provider)
        return proposed

    def reload(self) -> None:
        config = self.effective()
        try:
            providers = self._factory.build(config)
        except Exception:
            logger.exception("provider settings invalid; falling back to defaults")
            providers = self._factory.build(self._defaults)
        for provider in providers:
            self._registry.register(provider)

    @staticmethod
    def _validate(config: EffectiveProviderSettings) -> None:
        for field, label in _URL_FIELDS.items():
            value = getattr(config, field)
            if value is None:
                continue
            parsed = urlparse(value)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValidationError(f"{label} 必须是 http(s) 地址")
        if not config.bangumi_user_agent.strip():
            raise ValidationError("Bangumi User-Agent 不能为空")
        if not config.tmdb_language.strip():
            raise ValidationError("TMDB 主语言不能为空")
        if not config.tmdb_fallback_language.strip():
            raise ValidationError("TMDB 回退语言不能为空")
