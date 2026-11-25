from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SessionRecord:
    id: str
    user_id: int
    csrf_token: str
    expires_at_ms: int
