from __future__ import annotations

from pathlib import Path

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.library_stats import LibraryStatsRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.clock import now_ms
from app.domain.models.library import Library
from app.domain.models.library_stats import LibraryStats
from app.domain.models.source import SourceEndpoint
from app.domain.values.media_type import MediaType
from app.domain.values.paths import is_within, normalize_path, overlaps
from app.domain.values.write_options import (
    compact_write_options,
    resolve_write_options,
)
from app.errors import (
    LibraryRootOverlap,
    NotFound,
    ValidationError,
)

_PROVIDERS = {"tmdb", "bangumi"}


class LibraryService:
    def __init__(
        self,
        sources: SourceEndpointRepository,
        libraries: LibraryRepository,
        stats: LibraryStatsRepository,
    ) -> None:
        self._sources = sources
        self._libraries = libraries
        self._stats = stats

    def list_all(self) -> list[Library]:
        return self._libraries.list_all()

    def stats_for(self, library_id: int) -> LibraryStats:
        return self._stats.for_library(library_id)

    def stats_all(self) -> dict[int, LibraryStats]:
        return self._stats.for_all()

    def effective_writable(self, library: Library) -> tuple[bool, str | None]:
        source = self._sources.get(library.endpoint_id)
        if source is None:
            return False, "媒体源端点不存在"
        if not source.writable or not source.capabilities.can_write:
            return (
                False,
                source.capabilities.reason
                or source.last_error
                or "媒体源端点未通过写入预检",
            )
        if not library.writable:
            return False, "媒体库未通过写入预检"
        return True, None

    def get(self, library_id: int) -> Library:
        library = self._libraries.get(library_id)
        if library is None:
            raise NotFound("媒体库不存在")
        return library

    def create(
        self,
        *,
        name: str,
        endpoint_id: int,
        root_path: str,
        media_type: str,
        default_provider: str | None,
        provider_fallback: list[str] | None,
        language: str,
        exclusions: dict[str, object] | None,
        templates: dict[str, object] | None,
        auto_execute: bool,
        execution_concurrency: int = 4,
        write_options: dict[str, object] | None = None,
    ) -> Library:
        source = self._get_source(endpoint_id)
        media_type_value = self._parse_media_type(media_type)
        root = normalize_path(root_path)
        self._validate_root(source, root)
        self._check_overlap(endpoint_id, root)

        provider, fallback = self._provider_config(
            media_type_value, default_provider, provider_fallback
        )
        if not 1 <= execution_concurrency <= 16:
            raise ValidationError("execution_concurrency 必须是 1 到 16 的整数")
        stored_write_options = compact_write_options(
            resolve_write_options(write_options)
        )
        return self._libraries.create(
            name=name.strip(),
            endpoint_id=endpoint_id,
            root_path=root,
            media_type=media_type_value,
            default_provider=provider,
            provider_fallback=fallback,
            language=language or "zh-CN",
            exclusions=exclusions or {},
            templates=templates or {},
            auto_execute=auto_execute,
            execution_concurrency=execution_concurrency,
            write_options=stored_write_options,
            writable=source.writable,
            now_ms=now_ms(),
        )

    def update(
        self,
        library_id: int,
        *,
        name: str | None = None,
        root_path: str | None = None,
        media_type: str | None = None,
        default_provider: str | None = None,
        provider_fallback: list[str] | None = None,
        language: str | None = None,
        exclusions: dict[str, object] | None = None,
        templates: dict[str, object] | None = None,
        auto_execute: bool | None = None,
        execution_concurrency: int | None = None,
        write_options: dict[str, object] | None = None,
    ) -> Library:
        existing = self.get(library_id)
        source = self._get_source(existing.endpoint_id)
        new_media_type = (
            self._parse_media_type(media_type) if media_type is not None else existing.media_type
        )
        new_root = normalize_path(root_path) if root_path is not None else existing.root_path
        self._validate_root(source, new_root)
        self._check_overlap(existing.endpoint_id, new_root, exclude_id=library_id)

        provider = (
            default_provider
            if default_provider is not None
            else existing.default_provider
        )
        fallback = (
            provider_fallback
            if provider_fallback is not None
            else existing.provider_fallback
        )
        provider, fallback = self._provider_config(new_media_type, provider, fallback)

        new_concurrency = (
            execution_concurrency
            if execution_concurrency is not None
            else existing.execution_concurrency
        )
        if not 1 <= new_concurrency <= 16:
            raise ValidationError("execution_concurrency 必须是 1 到 16 的整数")
        new_write_options = (
            compact_write_options(resolve_write_options(write_options))
            if write_options is not None
            else existing.write_options
        )

        return self._libraries.update(
            library_id,
            name=(name.strip() if name is not None else existing.name),
            root_path=new_root,
            media_type=new_media_type,
            default_provider=provider,
            provider_fallback=fallback,
            language=language if language is not None else existing.language,
            exclusions=exclusions if exclusions is not None else existing.exclusions,
            templates=templates if templates is not None else existing.templates,
            auto_execute=(
                auto_execute if auto_execute is not None else existing.auto_execute
            ),
            execution_concurrency=new_concurrency,
            write_options=new_write_options,
            writable=source.writable,
            now_ms=now_ms(),
        )

    def delete(self, library_id: int) -> None:
        self.get(library_id)
        self._libraries.delete(library_id)

    def _get_source(self, endpoint_id: int) -> SourceEndpoint:
        source = self._sources.get(endpoint_id)
        if source is None:
            raise NotFound("媒体源端点不存在")
        return source

    @staticmethod
    def _parse_media_type(value: str) -> MediaType:
        try:
            return MediaType(value)
        except ValueError as exc:
            raise ValidationError("media_type 必须是 tv、anime 或 movie") from exc

    @staticmethod
    def _validate_root(source: SourceEndpoint, root: str) -> None:
        if source.type == "local":
            if not is_within(source.base_path or "", root):
                raise ValidationError("媒体库根路径必须位于源端点基础目录内")
            if not Path(root).is_dir():
                raise ValidationError("媒体库根路径不存在或不是目录")

    def _check_overlap(
        self, endpoint_id: int, root: str, exclude_id: int | None = None
    ) -> None:
        for library in self._libraries.list_by_endpoint(endpoint_id):
            if exclude_id is not None and library.id == exclude_id:
                continue
            if overlaps(library.root_path, root):
                raise LibraryRootOverlap()

    @staticmethod
    def _provider_config(
        media_type: MediaType,
        default_provider: str | None,
        provider_fallback: list[str] | None,
    ) -> tuple[str, list[str]]:
        if default_provider is None:
            provider = "bangumi" if media_type == MediaType.ANIME else "tmdb"
        else:
            if default_provider not in _PROVIDERS:
                raise ValidationError("default_provider 必须是 tmdb 或 bangumi")
            provider = default_provider

        if provider_fallback is None:
            fallback = ["bangumi", "tmdb"] if media_type == MediaType.ANIME else []
        else:
            invalid = [item for item in provider_fallback if item not in _PROVIDERS]
            if invalid:
                raise ValidationError("provider_fallback 包含未知的元数据源")
            fallback = list(provider_fallback)
        return provider, fallback
