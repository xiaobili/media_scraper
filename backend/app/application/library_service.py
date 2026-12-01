from __future__ import annotations

from pathlib import Path

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.library_stats import LibraryStatsRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.db.repositories.strm_artifacts import StrmArtifactRepository
from app.clock import now_ms
from app.domain.models.library import Library
from app.domain.models.library_stats import LibraryStats
from app.domain.models.source import SourceEndpoint
from app.domain.values.media_type import MediaType
from app.domain.values.paths import is_within, normalize_path, overlaps
from app.domain.values.strm import (
    StrmMirrorConfig,
    compact_strm_mirror_config,
    resolve_strm_mirror_config,
)
from app.domain.values.write_options import (
    compact_write_options,
    resolve_write_options,
)
from app.errors import (
    Conflict,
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
        artifacts: StrmArtifactRepository,
    ) -> None:
        self._sources = sources
        self._libraries = libraries
        self._stats = stats
        self._artifacts = artifacts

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

    def get_strm(
        self, library_id: int
    ) -> tuple[StrmMirrorConfig, int] | None:
        library = self.get(library_id)
        config = resolve_strm_mirror_config(library.strm)
        if config is None:
            return None
        return config, self._artifacts.count_active_by_library(library_id)

    def strm_destination_writable(self, config: StrmMirrorConfig) -> bool:
        source = self._sources.get(config.endpoint_id)
        return bool(
            source is not None
            and source.writable
            and source.capabilities.can_write
        )

    def update_strm(
        self,
        library_id: int,
        config: StrmMirrorConfig,
        *,
        keep_old_artifacts: bool = False,
    ) -> Library:
        library = self.get(library_id)
        self._validate_strm_config(library, config)
        existing = resolve_strm_mirror_config(library.strm)
        artifact_count = self._artifacts.count_active_by_library(library_id)
        target_changed = existing is None or (
            existing.mode,
            existing.endpoint_id,
            existing.root_path,
        ) != (config.mode, config.endpoint_id, config.root_path)
        if target_changed and artifact_count > 0:
            if not keep_old_artifacts:
                raise Conflict("请先清理当前镜像，或选择保留旧文件并解除登记")
            self._artifacts.mark_unregistered(library_id, now_ms())
        return self._libraries.update_strm(
            library_id, compact_strm_mirror_config(config), now_ms()
        )

    def clear_strm(
        self, library_id: int, *, keep_old_artifacts: bool = False
    ) -> Library:
        self.get(library_id)
        if self._artifacts.count_active_by_library(library_id) > 0:
            if not keep_old_artifacts:
                raise Conflict("请先清理当前镜像，或选择保留旧文件并解除登记")
            self._artifacts.mark_unregistered(library_id, now_ms())
        return self._libraries.update_strm(library_id, {}, now_ms())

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
        self._check_mirror_overlap(endpoint_id, root)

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
        self._check_mirror_overlap(
            existing.endpoint_id, new_root, exclude_id=library_id
        )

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

    def delete(self, library_id: int, *, keep_old_artifacts: bool = False) -> None:
        self.get(library_id)
        if (
            self._artifacts.count_active_by_library(library_id) > 0
            and not keep_old_artifacts
        ):
            raise Conflict("请先清理镜像，或选择保留旧文件并解除登记")
        self._libraries.delete(library_id)

    def _validate_strm_config(
        self, library: Library, config: StrmMirrorConfig
    ) -> None:
        if library.media_type == MediaType.MOVIE:
            raise ValidationError("电影库暂不支持 STRM 镜像")
        source = self._get_source(library.endpoint_id)
        if source.type != "openlist":
            raise ValidationError("只有 OpenList 源媒体库支持 STRM 镜像")
        destination = self._get_source(config.endpoint_id)
        expected_type = "local" if config.mode == "local_mirror" else "openlist"
        if destination.type != expected_type:
            raise ValidationError("镜像目标端点类型与模式不匹配")
        try:
            root = normalize_path(config.root_path)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        if destination.type == "local" and not is_within(
            destination.base_path or "", root
        ):
            raise ValidationError("镜像根路径必须位于目标端点基础目录内")
        for other in self._libraries.list_by_endpoint(config.endpoint_id):
            if overlaps(other.root_path, root):
                raise LibraryRootOverlap("镜像根与已有路径重叠")
        for other in self._libraries.list_all():
            if other.id == library.id:
                continue
            other_config = resolve_strm_mirror_config(other.strm)
            if (
                other_config is None
                or other_config.endpoint_id != config.endpoint_id
            ):
                continue
            if overlaps(other_config.root_path, root):
                raise LibraryRootOverlap("镜像根与已有路径重叠")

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

    def _check_mirror_overlap(
        self, endpoint_id: int, root: str, exclude_id: int | None = None
    ) -> None:
        for library in self._libraries.list_all():
            if exclude_id is not None and library.id == exclude_id:
                continue
            try:
                config = resolve_strm_mirror_config(library.strm)
            except ValueError:
                continue
            if config is None or config.endpoint_id != endpoint_id:
                continue
            if overlaps(config.root_path, root):
                raise LibraryRootOverlap("库根路径与已有 STRM 镜像根重叠")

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
