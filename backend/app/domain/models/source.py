from __future__ import annotations

from dataclasses import dataclass

from app.domain.values.capabilities import Capabilities


@dataclass(frozen=True, slots=True)
class SourceEndpoint:
    id: int
    name: str
    type: str
    base_path: str | None
    base_url: str | None
    auth_mode: str | None
    username: str | None
    capabilities: Capabilities
    writable: bool
    last_checked_at_ms: int | None
    last_error: str | None
    created_at_ms: int
    updated_at_ms: int
    strm_base_url: str | None = None
    strm_url_template: str | None = None
