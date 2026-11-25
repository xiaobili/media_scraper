from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TaskLog:
    id: int
    task_id: int
    level: str
    message: str
    detail: dict[str, object]
    created_at_ms: int
