from __future__ import annotations

from collections.abc import Iterable

from app.application.ports.metadata_provider import MetadataProvider
from app.errors import ProviderError


class ProviderRegistry:
    def __init__(self, providers: Iterable[MetadataProvider] = ()) -> None:
        self._providers: dict[str, MetadataProvider] = {}
        for provider in providers:
            self.register(provider)

    def register(self, provider: MetadataProvider) -> None:
        self._providers[provider.key] = provider

    def get(self, key: str) -> MetadataProvider:
        provider = self._providers.get(key)
        if provider is None:
            raise ProviderError(f"未知的元数据源: {key}")
        return provider

    def keys(self) -> list[str]:
        return sorted(self._providers)
