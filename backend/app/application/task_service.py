from __future__ import annotations

from collections.abc import Callable

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.plans import PlanRepository
from app.adapters.db.repositories.series import SeriesRepository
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
        series: SeriesRepository,
        plans: PlanRepository,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._tasks = tasks
        self._libraries = libraries
        self._series = series
        self._plans = plans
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

    def enqueue_match(self, library_id: int) -> Task:
        if self._libraries.get(library_id) is None:
            raise NotFound("媒体库不存在")
        return self._tasks.create(
            type="match",
            library_id=library_id,
            plan_id=None,
            params={},
            now_ms=self._clock(),
        )

    def enqueue_scrape(self, series_id: int, language: str | None) -> Task:
        series = self._series.get(series_id)
        if series is None:
            raise NotFound("剧集不存在")
        params: dict[str, object] = {"series_id": series_id}
        if language:
            params["language"] = language
        return self._tasks.create(
            type="scrape",
            library_id=series.library_id,
            plan_id=None,
            params=params,
            now_ms=self._clock(),
        )

    def enqueue_plan(
        self, library_id: int, mode: str, series_ids: list[int] | None = None
    ) -> Task:
        if self._libraries.get(library_id) is None:
            raise NotFound("媒体库不存在")
        if mode not in {"rename_in_place", "archive"}:
            raise ValidationError("mode 必须是 rename_in_place 或 archive")
        params: dict[str, object] = {"mode": mode}
        if series_ids is not None:
            params["series_ids"] = series_ids
        return self._tasks.create(
            type="plan",
            library_id=library_id,
            plan_id=None,
            params=params,
            now_ms=self._clock(),
        )

    def enqueue_execute(self, plan_id: int) -> Task:
        plan = self._plans.get(plan_id)
        if plan is None:
            raise NotFound("执行计划不存在")
        if plan.kind != "apply" or plan.status not in {
            "confirmed",
            "partial",
            "failed",
        }:
            raise Conflict("计划状态不允许执行")
        return self._tasks.create(
            type="execute",
            library_id=plan.library_id,
            plan_id=plan.id,
            params={},
            now_ms=self._clock(),
        )

    def enqueue_retry_failed(self, plan_id: int) -> Task:
        plan = self._plans.get(plan_id)
        if plan is None:
            raise NotFound("执行计划不存在")
        if plan.kind != "apply" or plan.status not in {"partial", "failed"}:
            raise Conflict("计划状态不允许重试失败条目")
        return self._tasks.create(
            type="execute",
            library_id=plan.library_id,
            plan_id=plan.id,
            params={"plan_id": plan.id, "only_failed": True},
            now_ms=self._clock(),
        )

    def enqueue_undo(self, plan_id: int) -> Task:
        plan = self._plans.get(plan_id)
        if plan is None:
            raise NotFound("执行计划不存在")
        if plan.kind != "apply" or plan.status not in {"completed", "partial"}:
            raise Conflict("计划状态不允许撤销")
        return self._tasks.create(
            type="undo",
            library_id=plan.library_id,
            plan_id=plan.id,
            params={},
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
        return self._tasks.create(
            type=task.type,
            library_id=task.library_id,
            plan_id=task.plan_id,
            params=task.params,
            now_ms=self._clock(),
            retry_of_task_id=task.id,
        )
