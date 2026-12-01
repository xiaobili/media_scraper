from __future__ import annotations

from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field

from app.api.schemas.base import OmitNoneModel
from app.api.schemas.enums import MediaTypeValue, ProviderKey
from app.domain.models.library import Library
from app.domain.models.library_stats import LibraryStats
from app.domain.values.write_options import resolve_write_options, write_options_payload


class LibraryExclusions(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    extensions: list[str] | None = None
    dirs: list[str] | None = None
    keywords: list[str] | None = None
    globs: list[str] | None = None
    min_size_bytes: int | None = None


class LibraryTemplates(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    rename_in_place: dict[str, str] | None = None
    archive: dict[str, str] | None = None


class ImageWriteOptions(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    enabled: bool | None = None
    poster: bool | None = None
    fanart: bool | None = None
    season_poster: bool | None = None
    thumb: bool | None = None


class LibraryWriteOptions(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    nfo: bool | None = None
    images: ImageWriteOptions | None = None


class ImageWriteOptionsOut(BaseModel):
    enabled: bool
    poster: bool
    fanart: bool
    season_poster: bool
    thumb: bool


class WriteOptionsOut(BaseModel):
    nfo: bool
    images: ImageWriteOptionsOut

    @classmethod
    def from_domain(cls, raw: dict[str, object]) -> WriteOptionsOut:
        payload = write_options_payload(resolve_write_options(raw))
        return cls.model_validate(payload)


class LibraryStatsOut(BaseModel):
    series: int = 0
    episodes: int = 0
    unrecognized: int = 0
    review_pending: int = 0
    missing_files: int = 0

    @classmethod
    def from_domain(cls, stats: LibraryStats) -> LibraryStatsOut:
        return cls(
            series=stats.series,
            episodes=stats.episodes,
            unrecognized=stats.unrecognized,
            review_pending=stats.review_pending,
            missing_files=stats.missing_files,
        )


class TemplatePreviewContext(BaseModel):
    title: str | None = None
    original_title: str | None = None
    year: int | None = None
    season: int | None = None
    episode: int | None = None
    episode_end: int | None = None
    episode_title: str | None = None
    quality: str | None = None
    source: str | None = None
    group: str | None = None
    ext: str = ".mkv"


class TemplatePreviewRequest(BaseModel):
    mode: Literal["rename_in_place", "archive"]
    media_type: Literal["tv", "anime", "movie"] | None = None
    template: str | None = None
    context: TemplatePreviewContext = Field(default_factory=TemplatePreviewContext)


class TemplatePreviewOut(BaseModel):
    rendered: str
    valid: bool
    error: str | None
    warnings: list[str]


class ExclusionsPreviewRequest(BaseModel):
    exclusions: dict[str, object] | None = None
    limit: int = Field(default=200, ge=1, le=1000)


class ExclusionSampleOut(BaseModel):
    path: str
    relative_path: str
    allowed: bool
    reason: str | None


class ExclusionsPreviewOut(BaseModel):
    scanned: int
    allowed: int
    excluded: int
    truncated: bool
    samples: list[ExclusionSampleOut]


class LibraryStrmWriteOptions(OmitNoneModel):
    nfo: bool | None = None
    poster: bool | None = None
    fanart: bool | None = None
    season_poster: bool | None = None
    thumb: bool | None = None


class LibraryStrmConfigBody(BaseModel):
    mode: Literal["local_mirror", "openlist_mirror"]
    endpoint_id: int
    root_path: str
    write_options: LibraryStrmWriteOptions = Field(
        default_factory=LibraryStrmWriteOptions
    )


class LibraryStrmUpdate(BaseModel):
    config: LibraryStrmConfigBody | None = None
    mode: Literal["local_mirror", "openlist_mirror"] | None = None
    endpoint_id: int | None = None
    root_path: str | None = None
    write_options: LibraryStrmWriteOptions | None = None
    keep_old_artifacts: bool = False

    def resolved(self) -> LibraryStrmConfigBody:
        if self.config is not None:
            return self.config
        if self.mode is None or self.endpoint_id is None or self.root_path is None:
            raise ValueError("mode、endpoint_id 与 root_path 必须同时提供")
        return LibraryStrmConfigBody(
            mode=self.mode,
            endpoint_id=self.endpoint_id,
            root_path=self.root_path,
            write_options=self.write_options or LibraryStrmWriteOptions(),
        )


class LibraryStrmOut(BaseModel):
    mode: Literal["local_mirror", "openlist_mirror"]
    endpoint_id: int
    root_path: str
    write_options: dict[str, object]
    artifact_count: int
    destination_writable: bool = False


class StrmPlanCreateRequest(BaseModel):
    series_ids: list[int] | None = None


class LibraryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    endpoint_id: int
    root_path: str
    media_type: MediaTypeValue
    default_provider: ProviderKey | None = None
    provider_fallback: list[ProviderKey] | None = None
    language: str = "zh-CN"
    exclusions: LibraryExclusions = Field(default_factory=LibraryExclusions)
    templates: LibraryTemplates = Field(default_factory=LibraryTemplates)
    execution_concurrency: int = Field(default=4, ge=1, le=16)
    write_options: LibraryWriteOptions = Field(default_factory=LibraryWriteOptions)
    auto_execute: bool = False


class LibraryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    root_path: str | None = None
    media_type: MediaTypeValue | None = None
    default_provider: ProviderKey | None = None
    provider_fallback: list[ProviderKey] | None = None
    language: str | None = None
    exclusions: LibraryExclusions | None = None
    templates: LibraryTemplates | None = None
    execution_concurrency: int | None = Field(default=None, ge=1, le=16)
    write_options: LibraryWriteOptions | None = None
    auto_execute: bool | None = None


class LibraryOut(BaseModel):
    id: int
    name: str
    endpoint_id: int
    root_path: str
    media_type: MediaTypeValue
    default_provider: ProviderKey | None
    provider_fallback: list[ProviderKey]
    language: str
    exclusions: LibraryExclusions
    templates: LibraryTemplates
    execution_concurrency: int
    write_options: WriteOptionsOut
    strm: LibraryStrmOut | None = None
    scan_schedule: str | None
    auto_execute: bool
    writable: bool
    effective_writable: bool = False
    read_only_reason: str | None = None
    stats: LibraryStatsOut = Field(default_factory=LibraryStatsOut)
    last_scan_at_ms: int | None
    created_at_ms: int
    updated_at_ms: int

    @classmethod
    def from_domain(
        cls,
        library: Library,
        *,
        stats: LibraryStats | None = None,
        effective_writable: bool | None = None,
        read_only_reason: str | None = None,
        strm: LibraryStrmOut | None = None,
    ) -> LibraryOut:
        return cls(
            id=library.id,
            name=library.name,
            endpoint_id=library.endpoint_id,
            root_path=library.root_path,
            media_type=cast(MediaTypeValue, str(library.media_type)),
            default_provider=cast(ProviderKey | None, library.default_provider),
            provider_fallback=[
                cast(ProviderKey, item) for item in library.provider_fallback
            ],
            language=library.language,
            exclusions=LibraryExclusions.model_validate(library.exclusions),
            templates=LibraryTemplates.model_validate(library.templates),
            execution_concurrency=library.execution_concurrency,
            write_options=WriteOptionsOut.from_domain(library.write_options),
            strm=strm,
            scan_schedule=library.scan_schedule,
            auto_execute=library.auto_execute,
            writable=library.writable,
            effective_writable=(
                library.writable if effective_writable is None else effective_writable
            ),
            read_only_reason=read_only_reason,
            stats=(
                LibraryStatsOut.from_domain(stats)
                if stats is not None
                else LibraryStatsOut()
            ),
            last_scan_at_ms=library.last_scan_at_ms,
            created_at_ms=library.created_at_ms,
            updated_at_ms=library.updated_at_ms,
        )
