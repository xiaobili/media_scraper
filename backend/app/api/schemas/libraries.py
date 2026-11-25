from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.domain.models.library import Library


class LibraryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    endpoint_id: int
    root_path: str
    media_type: Literal["tv", "anime", "movie"]
    default_provider: Literal["tmdb", "bangumi"] | None = None
    provider_fallback: list[Literal["tmdb", "bangumi"]] | None = None
    language: str = "zh-CN"
    exclusions: dict[str, object] = Field(default_factory=dict)
    templates: dict[str, object] = Field(default_factory=dict)
    auto_execute: bool = False


class LibraryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    root_path: str | None = None
    media_type: Literal["tv", "anime", "movie"] | None = None
    default_provider: Literal["tmdb", "bangumi"] | None = None
    provider_fallback: list[Literal["tmdb", "bangumi"]] | None = None
    language: str | None = None
    exclusions: dict[str, object] | None = None
    templates: dict[str, object] | None = None
    auto_execute: bool | None = None


class LibraryOut(BaseModel):
    id: int
    name: str
    endpoint_id: int
    root_path: str
    media_type: str
    default_provider: str | None
    provider_fallback: list[str]
    language: str
    exclusions: dict[str, object]
    templates: dict[str, object]
    scan_schedule: str | None
    auto_execute: bool
    writable: bool
    last_scan_at_ms: int | None
    created_at_ms: int
    updated_at_ms: int

    @classmethod
    def from_domain(cls, library: Library) -> LibraryOut:
        return cls(
            id=library.id,
            name=library.name,
            endpoint_id=library.endpoint_id,
            root_path=library.root_path,
            media_type=str(library.media_type),
            default_provider=library.default_provider,
            provider_fallback=library.provider_fallback,
            language=library.language,
            exclusions=library.exclusions,
            templates=library.templates,
            scan_schedule=library.scan_schedule,
            auto_execute=library.auto_execute,
            writable=library.writable,
            last_scan_at_ms=library.last_scan_at_ms,
            created_at_ms=library.created_at_ms,
            updated_at_ms=library.updated_at_ms,
        )
