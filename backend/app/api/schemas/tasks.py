from __future__ import annotations

from typing import Literal, cast

from pydantic import BaseModel, ConfigDict

from app.api.schemas.base import OmitNoneModel
from app.api.schemas.enums import TaskStatus, TaskType
from app.domain.models.task import Task
from app.domain.models.task_log import TaskLog


class ScanRequest(BaseModel):
    path: str | None = None
    sub_path: str | None = None  # deprecated alias for path
    full: bool = False


class TaskParams(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    path: str | None = None
    sub_path: str | None = None
    full: bool | None = None
    mode: Literal["rename_in_place", "archive", "strm"] | None = None
    cleanup: bool | None = None
    series_id: int | None = None
    plan_id: int | None = None
    language: str | None = None
    only_failed: bool | None = None


class TaskCounts(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    done: int | None = None
    total: int | None = None
    failed: int | None = None
    skipped: int | None = None


class TaskResult(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    plan_id: int | None = None
    items: int | None = None
    status: str | None = None
    succeeded: int | None = None
    skipped: int | None = None
    failed: int | None = None
    scanned_files: int | None = None
    indexed: int | None = None
    parsed: int | None = None
    unrecognized: int | None = None
    unchanged: int | None = None
    excluded: int | None = None
    non_video: int | None = None
    series_count: int | None = None
    missing: int | None = None
    matched: int | None = None
    low_confidence: int | None = None
    unmatched: int | None = None
    provider: str | None = None
    subject_id: str | None = None
    seasons: int | None = None
    episodes: int | None = None


class TaskOut(BaseModel):
    id: int
    type: TaskType
    library_id: int | None
    plan_id: int | None
    retry_of_task_id: int | None
    status: TaskStatus
    progress: float
    counts: TaskCounts
    params: TaskParams
    result: TaskResult | None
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
            type=cast(TaskType, task.type),
            library_id=task.library_id,
            plan_id=task.plan_id,
            retry_of_task_id=task.retry_of_task_id,
            status=cast(TaskStatus, task.status),
            progress=task.progress,
            counts=TaskCounts.model_validate(task.counts),
            params=TaskParams.model_validate(task.params),
            result=(
                TaskResult.model_validate(task.result)
                if task.result is not None
                else None
            ),
            error_code=task.error_code,
            error_message=task.error_message,
            cancel_requested=task.cancel_requested,
            created_at_ms=task.created_at_ms,
            started_at_ms=task.started_at_ms,
            finished_at_ms=task.finished_at_ms,
        )


class TaskLogOut(BaseModel):
    id: int
    task_id: int
    level: str
    message: str
    detail: dict[str, object]
    created_at_ms: int

    @classmethod
    def from_domain(cls, log: TaskLog) -> TaskLogOut:
        return cls(
            id=log.id,
            task_id=log.task_id,
            level=log.level,
            message=log.message,
            detail=log.detail,
            created_at_ms=log.created_at_ms,
        )
