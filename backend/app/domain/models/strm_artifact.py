from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StrmArtifact:
    id: int
    library_id: int
    endpoint_id: int
    series_id: int | None
    kind: str
    source_path: str | None
    dst_path: str
    content_sha256: str | None
    content_text: str | None
    source_url: str | None
    size_bytes: int | None
    mtime_ms: int | None
    state: str
    created_at_ms: int
    updated_at_ms: int
