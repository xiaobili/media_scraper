from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Task:
    id: int
    type: str
    library_id: int | None
    plan_id: int | None
    retry_of_task_id: int | None
    status: str
    progress: float
    counts: dict[str, int]
    params: dict[str, object]
    result: dict[str, object] | None
    error_code: str | None
    error_message: str | None
    cancel_requested: bool
    lease_owner: str | None
    lease_expires_at_ms: int | None
    heartbeat_at_ms: int | None
    started_at_ms: int | None
    finished_at_ms: int | None
    created_at_ms: int
    updated_at_ms: int
