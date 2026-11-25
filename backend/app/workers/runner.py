from __future__ import annotations

import asyncio
import logging
import threading
from dataclasses import asdict
from typing import Any

from app.adapters.db.repositories.tasks import TaskRepository
from app.adapters.events import EventBroker
from app.application.scan_service import ScanService
from app.domain.models.task import Task

logger = logging.getLogger(__name__)


class TaskCancelled(Exception):
    pass


class TaskRunner:
    def __init__(
        self,
        tasks: TaskRepository,
        scan_service: ScanService,
        broker: EventBroker,
        poll_seconds: float = 0.25,
    ) -> None:
        self._tasks = tasks
        self._scan_service = scan_service
        self._broker = broker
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
        while not self._stop.is_set():
            try:
                task = self._tasks.claim(self._owner, _now_ms())
            except RuntimeError:
                # The database was closed during shutdown.
                break
            if task is None:
                self._stop.wait(self._poll_seconds)
                continue
            if task.cancel_requested:
                self._finish(task, "canceled", None, None)
                continue
            try:
                if task.type == "scan":
                    self._with_heartbeat(task)
                else:
                    self._finish(
                        task,
                        "failed",
                        None,
                        f"不支持的任务类型: {task.type}",
                    )
            except TaskCancelled:
                self._finish(task, "canceled", None, None)
            except Exception as exc:
                logger.exception("task failed", extra={"task_id": task.id})
                self._finish(task, "failed", None, str(exc))

    def _with_heartbeat(self, task: Task) -> None:
        stop = threading.Event()

        def heartbeat() -> None:
            while not stop.wait(10.0):
                self._tasks.heartbeat(task.id, _now_ms())

        thread = threading.Thread(
            target=heartbeat, name=f"task-heartbeat-{task.id}", daemon=True
        )
        thread.start()
        try:
            self._run_scan(task)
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
            if self._tasks.is_cancelled(task.id):
                raise TaskCancelled()
            progress = (scanned / total) if total else 0.0
            message = f"扫描中，已处理 {scanned}/{total} 个文件"
            self._tasks.update_progress(
                task.id,
                progress=progress,
                counts={"scanned": scanned, "total": total},
                now_ms=_now_ms(),
            )
            self._broker.publish(
                "task.progress",
                {
                    "task_id": task.id,
                    "type": task.type,
                    "status": "running",
                    "progress": progress,
                    "counts": {"scanned": scanned, "total": total},
                    "message": message,
                },
            )

        result = self._scan_service.scan_library(
            task.library_id,
            sub_path_value,
            progress=on_progress,
            full=full,
        )
        self._finish(task, "succeeded", asdict(result), None)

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
        self._broker.publish(
            "task.finished",
            {
                "task_id": task.id,
                "type": task.type,
                "status": status,
                "error": error,
            },
        )


def _now_ms() -> int:
    from app.clock import now_ms

    return now_ms()
