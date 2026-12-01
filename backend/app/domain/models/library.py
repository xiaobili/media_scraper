from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.values.media_type import MediaType


@dataclass(frozen=True, slots=True)
class Library:
    id: int
    name: str
    endpoint_id: int
    root_path: str
    media_type: MediaType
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
    execution_concurrency: int = 4
    write_options: dict[str, object] = field(default_factory=dict)
    strm: dict[str, object] = field(default_factory=dict)
