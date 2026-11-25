from __future__ import annotations

from collections.abc import Callable

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.tasks import TaskRepository
from app.clock import now_ms
from app.domain.models.task import Task
from app.errors import Conflict, NotFound, ValidationError

_RETRYABLE = {"failed", "canceled", "interrupted", "partial"}


class TaskService:
    def __init__(
        self,
        tasks: TaskRepository,
        libraries: LibraryRepository,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._tasks = tasks
        self._libraries = libraries
        self._clock = clock

    def enqueue_scan(
        self, library_id: int, path: str | None, full: bool = False
    ) -> Task:
        if self._libraries.get(library_id) is None:
            raise NotFound("媒体库不存在")
        params: dict[str, object] = {"full": full}
        if path is not None:
            params["path"] = path
        return self._tasks.create(
            type="scan",
            library_id=library_id,
            plan_id=None,
            params=params,
            now_ms=self._clock(),
        )

    def get(self, task_id: int) -> Task:
        task = self._tasks.get(task_id)
        if task is None:
            raise NotFound("任务不存在")
        return task

    def list_page(
        self,
        *,
        status: str | None,
        type: str | None,
        library_id: int | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Task], int]:
        page = max(page, 1)
        page_size = min(max(page_size, 1), 200)
        return self._tasks.list_page(
            status=status,
            type=type,
            library_id=library_id,
            limit=page_size,
            offset=(page - 1) * page_size,
        )

    def cancel(self, task_id: int) -> Task:
        task = self.get(task_id)
        if task.status not in {"pending", "running"}:
            raise Conflict("任务已结束，不能取消")
        updated = self._tasks.cancel(task_id, self._clock())
        if updated is None:
            raise NotFound("任务不存在")
        return updated

    def retry(self, task_id: int) -> Task:
        task = self.get(task_id)
        if task.status not in _RETRYABLE:
            raise Conflict("当前任务状态不允许重试")
        if task.type != "scan":
            raise ValidationError("当前版本仅支持扫描任务重试")
        return self._tasks.create(
            type=task.type,
            library_id=task.library_id,
            plan_id=task.plan_id,
            params=task.params,
            now_ms=self._clock(),
            retry_of_task_id=task.id,
        )
