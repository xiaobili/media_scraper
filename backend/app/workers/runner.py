from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from app.adapters.db.repositories.plans import PlanRepository
from app.adapters.db.repositories.task_logs import TaskLogRepository
from app.adapters.db.repositories.tasks import TaskRepository
from app.adapters.events import EventBroker
from app.application.execute_service import ExecuteService
from app.application.match_service import MatchService
from app.application.plan_service import PlanService
from app.application.scan_service import ScanService
from app.application.scrape_service import ScrapeService
from app.application.strm_execute_service import StrmExecuteService
from app.application.strm_plan_service import (
    STRM_NO_CHANGES_MESSAGE,
    StrmPlanService,
)
from app.application.strm_undo_service import StrmUndoService
from app.application.undo_service import UndoService
from app.domain.models.task import Task

logger = logging.getLogger(__name__)


class TaskCancelled(Exception):
    pass


class TaskRunner:
    def __init__(
        self,
        tasks: TaskRepository,
        plans: PlanRepository,
        scan_service: ScanService,
        match_service: MatchService,
        scrape_service: ScrapeService,
        plan_service: PlanService,
        strm_plan_service: StrmPlanService,
        execute_service: ExecuteService,
        strm_execute_service: StrmExecuteService,
        undo_service: UndoService,
        strm_undo_service: StrmUndoService,
        broker: EventBroker,
        logs: TaskLogRepository,
        poll_seconds: float = 0.25,
    ) -> None:
        self._tasks = tasks
        self._plans = plans
        self._scan_service = scan_service
        self._match_service = match_service
        self._scrape_service = scrape_service
        self._plan_service = plan_service
        self._strm_plan_service = strm_plan_service
        self._execute_service = execute_service
        self._strm_execute_service = strm_execute_service
        self._undo_service = undo_service
        self._strm_undo_service = strm_undo_service
        self._broker = broker
        self._logs = logs
        self._poll_seconds = poll_seconds
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._owner = f"runner-{id(self)}"

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        self._broker.bind_loop(loop)
        self._thread = threading.Thread(
            target=self._run, name="media-scraper-tasks", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)

    def _run(self) -> None:
        self._tasks.recover_interrupted(_now_ms())
        handlers: dict[str, Callable[[Task], None]] = {
            "scan": self._run_scan,
            "match": self._run_match,
            "scrape": self._run_scrape,
            "plan": self._run_plan,
            "execute": self._run_execute,
            "undo": self._run_undo,
        }
        while not self._stop.is_set():
            try:
                task = self._tasks.claim(self._owner, _now_ms())
            except RuntimeError:
                break
            if task is None:
                self._stop.wait(self._poll_seconds)
                continue
            self._logs.append(
                task_id=task.id,
                level="info",
                message=f"任务开始: {task.type}",
                detail={"type": task.type, "params": task.params},
                now_ms=_now_ms(),
            )
            if task.cancel_requested:
                self._finish(task, "canceled", None, None)
                continue
            handler = handlers.get(task.type)
            if handler is None:
                self._finish(task, "failed", None, f"不支持的任务类型: {task.type}")
                continue
            try:
                self._with_heartbeat(task, handler)
            except TaskCancelled:
                self._finish(task, "canceled", None, None)
            except Exception as exc:
                logger.exception("task failed", extra={"task_id": task.id})
                self._finish(task, "failed", None, str(exc))

    def _with_heartbeat(self, task: Task, handler: Callable[[Task], None]) -> None:
        stop = threading.Event()

        def heartbeat() -> None:
            while not stop.wait(10.0):
                self._tasks.heartbeat(task.id, _now_ms())

        thread = threading.Thread(
            target=heartbeat, name=f"task-heartbeat-{task.id}", daemon=True
        )
        thread.start()
        try:
            handler(task)
        finally:
            stop.set()
            thread.join(timeout=1.0)

    def _run_scan(self, task: Task) -> None:
        if task.library_id is None:
            raise ValueError("扫描任务缺少媒体库")
        sub_path = task.params.get("path") or task.params.get("sub_path")
        sub_path_value = sub_path if isinstance(sub_path, str) else None
        full = bool(task.params.get("full", False))

        def on_progress(scanned: int, total: int) -> None:
            self._task_progress(task, scanned, total, f"扫描中 {scanned}/{total}")

        result = self._scan_service.scan_library(
            task.library_id,
            sub_path_value,
            progress=on_progress,
            full=full,
        )
        self._finish(task, "succeeded", asdict(result), None)

    def _run_match(self, task: Task) -> None:
        if task.library_id is None:
            raise ValueError("匹配任务缺少媒体库")
        if self._tasks.is_cancelled(task.id):
            raise TaskCancelled()
        summary = self._match_service.auto_match_library(
            task.library_id,
            progress=lambda done, total: self._task_progress(
                task, done, total, f"匹配中 {done}/{total}"
            ),
            should_cancel=lambda: self._tasks.is_cancelled(task.id),
        )
        status = "canceled" if self._tasks.is_cancelled(task.id) else "succeeded"
        self._finish(task, status, asdict(summary), None)

    def _run_scrape(self, task: Task) -> None:
        series_id = task.params.get("series_id")
        if not isinstance(series_id, int):
            raise ValueError("刮削任务缺少剧集")
        if self._tasks.is_cancelled(task.id):
            raise TaskCancelled()
        language = task.params.get("language")
        summary = self._scrape_service.scrape_series(
            series_id,
            language if isinstance(language, str) else None,
            progress=lambda done, total: self._task_progress(
                task, done, total, f"刮削中 {done}/{total}"
            ),
        )
        self._finish(task, "succeeded", asdict(summary), None)

    def _run_plan(self, task: Task) -> None:
        if task.library_id is None:
            raise ValueError("计划任务缺少媒体库")
        mode = task.params.get("mode")
        if not isinstance(mode, str):
            raise ValueError("计划任务缺少模式")
        raw_series_ids = task.params.get("series_ids")
        if raw_series_ids is None:
            series_ids = None
        elif isinstance(raw_series_ids, list):
            series_ids = []
            for series_id in raw_series_ids:
                if not isinstance(series_id, int) or isinstance(series_id, bool):
                    raise ValueError("计划任务包含无效的剧集范围")
                series_ids.append(series_id)
        else:
            raise ValueError("计划任务包含无效的剧集范围")
        if self._tasks.is_cancelled(task.id):
            raise TaskCancelled()
        if mode == "strm":
            plan = self._strm_plan_service.build(
                task.library_id,
                progress=lambda done, total: self._task_progress(
                    task, done, total, f"生成镜像计划中 {done}/{total}"
                ),
                series_ids=series_ids,
                cleanup=bool(task.params.get("cleanup", False)),
            )
            if plan is None:
                self._finish(
                    task,
                    "succeeded",
                    {
                        "plan_id": None,
                        "items": 0,
                        "message": STRM_NO_CHANGES_MESSAGE,
                    },
                    None,
                )
                return
        else:
            plan = self._plan_service.build(
                task.library_id,
                mode,
                progress=lambda done, total: self._task_progress(
                    task, done, total, f"生成计划中 {done}/{total}"
                ),
                series_ids=series_ids,
            )
        self._finish(
            task,
            "succeeded",
            {"plan_id": plan.id, "items": len(plan.items)},
            None,
        )

    def _run_execute(self, task: Task) -> None:
        plan_id = task.params.get("plan_id") or task.plan_id
        if not isinstance(plan_id, int):
            raise ValueError("执行任务缺少计划")
        if self._tasks.is_cancelled(task.id):
            raise TaskCancelled()

        plan = self._plans.get(plan_id)
        if plan is not None and plan.kind == "strm":
            summary = self._strm_execute_service.execute(
                plan_id,
                progress=lambda done, total, failed: self._plan_progress(
                    task, plan_id, done, total, failed
                ),
                should_cancel=lambda: self._tasks.is_cancelled(task.id),
                only_failed=bool(task.params.get("only_failed", False)),
            )
        else:
            summary = self._execute_service.execute(
                plan_id,
                progress=lambda done, total, failed: self._plan_progress(
                    task, plan_id, done, total, failed
                ),
                should_cancel=lambda: self._tasks.is_cancelled(task.id),
                only_failed=bool(task.params.get("only_failed", False)),
            )
        status = _task_status(summary.status)
        self._broker.publish(
            "plan.finished",
            {
                "plan_id": plan_id,
                "status": summary.status,
                "summary": asdict(summary),
            },
        )
        self._finish(task, status, asdict(summary), None)

    def _run_undo(self, task: Task) -> None:
        plan_id = task.params.get("plan_id") or task.plan_id
        if not isinstance(plan_id, int):
            raise ValueError("撤销任务缺少计划")
        if self._tasks.is_cancelled(task.id):
            raise TaskCancelled()

        plan = self._plans.get(plan_id)
        if plan is not None and plan.kind == "strm":
            summary = self._strm_undo_service.undo(
                plan_id,
                progress=lambda done, total, failed: self._plan_progress(
                    task, plan_id, done, total, failed
                ),
                should_cancel=lambda: self._tasks.is_cancelled(task.id),
            )
        else:
            summary = self._undo_service.undo(
                plan_id,
                progress=lambda done, total, failed: self._plan_progress(
                    task, plan_id, done, total, failed
                ),
                should_cancel=lambda: self._tasks.is_cancelled(task.id),
            )
        status = _task_status(summary.status)
        self._broker.publish(
            "plan.finished",
            {
                "plan_id": plan_id,
                "status": summary.status,
                "summary": asdict(summary),
            },
        )
        self._finish(task, status, asdict(summary), None)

    def _task_progress(self, task: Task, done: int, total: int, message: str) -> None:
        progress = (done / total) if total else 0.0
        self._tasks.update_progress(
            task.id,
            progress=progress,
            counts={"done": done, "total": total},
            now_ms=_now_ms(),
        )
        self._broker.publish(
            "task.progress",
            {
                "task_id": task.id,
                "type": task.type,
                "status": "running",
                "progress": progress,
                "counts": {"done": done, "total": total},
                "message": message,
            },
        )

    def _plan_progress(
        self,
        task: Task,
        plan_id: int,
        done: int,
        total: int,
        failed: int,
    ) -> None:
        self._task_progress(task, done, total, f"执行中 {done}/{total}")
        self._broker.publish(
            "plan.progress",
            {
                "plan_id": plan_id,
                "status": "running",
                "done": done,
                "total": total,
                "failed": failed,
            },
        )

    def _finish(
        self,
        task: Task,
        status: str,
        result: dict[str, Any] | None,
        error: str | None,
    ) -> None:
        self._tasks.finish(
            task.id,
            status=status,
            result=result,
            error_code="TASK_FAILED" if status == "failed" else None,
            error_message=error,
            now_ms=_now_ms(),
        )
        level = (
            "error"
            if status == "failed"
            else "warning"
            if status in {"partial", "canceled", "interrupted"}
            else "info"
        )
        self._logs.append(
            task_id=task.id,
            level=level,
            message=f"任务结束: {status}",
            detail={"status": status, "result": result, "error": error},
            now_ms=_now_ms(),
        )
        self._broker.publish(
            "task.finished",
            {
                "task_id": task.id,
                "type": task.type,
                "status": status,
                "error": error,
            },
        )


def _task_status(result_status: str) -> str:
    return {
        "completed": "succeeded",
        "partial": "partial",
        "failed": "failed",
        "canceled": "canceled",
    }.get(result_status, "succeeded")


def _now_ms() -> int:
    from app.clock import now_ms

    return now_ms()
