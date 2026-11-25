from __future__ import annotations

from pydantic import BaseModel

from app.domain.models.task import Task


class ScanRequest(BaseModel):
    path: str | None = None
    sub_path: str | None = None  # deprecated alias for path
    full: bool = False


class TaskOut(BaseModel):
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
    created_at_ms: int
    started_at_ms: int | None
    finished_at_ms: int | None

    @classmethod
    def from_domain(cls, task: Task) -> TaskOut:
        return cls(
            id=task.id,
            type=task.type,
            library_id=task.library_id,
            plan_id=task.plan_id,
            retry_of_task_id=task.retry_of_task_id,
            status=task.status,
            progress=task.progress,
            counts=task.counts,
            params=task.params,
            result=task.result,
            error_code=task.error_code,
            error_message=task.error_message,
            cancel_requested=task.cancel_requested,
            created_at_ms=task.created_at_ms,
            started_at_ms=task.started_at_ms,
            finished_at_ms=task.finished_at_ms,
        )
