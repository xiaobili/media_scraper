from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.operations import OperationRepository
from app.adapters.db.repositories.plans import PlanRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.db.repositories.strm_artifacts import StrmArtifactRepository
from app.adapters.storage.base import StorageBackend
from app.adapters.storage.factory import StorageFactory
from app.application.dto import ExecutionSummary
from app.application.file_writers import upload_bytes, upload_image_file
from app.application.ports.image_fetcher import ImageFetcher
from app.clock import now_ms
from app.domain.models.plan import Plan, PlanItem
from app.domain.services.execution_policy import effective_execution_workers
from app.domain.services.strm_reconcile import text_sha256
from app.errors import (
    Conflict,
    NotFound,
    PermissionDenied,
    StorageError,
    ValidationError,
)

_TEXT_KINDS = {"strm", "episode_nfo", "series_nfo"}


class StrmExecuteService:
    def __init__(
        self,
        plans: PlanRepository,
        operations: OperationRepository,
        libraries: LibraryRepository,
        sources: SourceEndpointRepository,
        artifacts: StrmArtifactRepository,
        storage_factory: StorageFactory,
        image_fetcher: ImageFetcher | None = None,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._plans = plans
        self._operations = operations
        self._libraries = libraries
        self._sources = sources
        self._artifacts = artifacts
        self._storage_factory = storage_factory
        self._image_fetcher = image_fetcher
        self._clock = clock

    def execute(
        self,
        plan_id: int,
        progress: Callable[[int, int, int], None] | None = None,
        should_cancel: Callable[[], bool] | None = None,
        only_failed: bool = False,
    ) -> ExecutionSummary:
        plan = self._plans.get(plan_id)
        if plan is None:
            raise NotFound("执行计划不存在")
        if plan.kind != "strm":
            raise ValidationError("只能执行 STRM 计划")
        summary_config = plan.summary.get("strm")
        if not isinstance(summary_config, dict):
            raise ValidationError("STRM 计划缺少镜像配置快照")
        endpoint_id = summary_config.get("endpoint_id")
        root_path = summary_config.get("root_path")
        if not isinstance(endpoint_id, int) or not isinstance(root_path, str):
            raise ValidationError("STRM 计划缺少目标端点或镜像根")
        destination = self._sources.get(endpoint_id)
        if destination is None:
            raise NotFound("镜像目标端点不存在")
        if not destination.writable or not destination.capabilities.can_write:
            raise PermissionDenied("镜像目标端点为只读，不能执行写入")
        library = self._libraries.get(plan.library_id)
        if library is None:
            raise NotFound("媒体库不存在")
        workers = effective_execution_workers(
            library.execution_concurrency, destination.type
        )
        storage = self._storage_factory.for_source(destination)

        now = self._clock()
        if not self._plans.transition_status(
            plan_id, ["confirmed", "partial", "failed"], "executing", now
        ):
            raise Conflict("计划正在执行或状态不允许执行")

        counts = {"succeeded": 0, "skipped": 0, "failed": 0, "done": 0}
        optional_failures = 0
        state_lock = threading.Lock()
        dir_lock = threading.Lock()
        cancel_event = threading.Event()
        cancel_requested = threading.Event()
        errors: list[BaseException] = []
        total = len(plan.items)

        def run_item(item: PlanItem) -> None:
            nonlocal optional_failures
            if cancel_event.is_set():
                return
            if should_cancel is not None and should_cancel():
                cancel_requested.set()
                cancel_event.set()
                return
            try:
                if item.status == "succeeded":
                    status, error, extra_failures = "succeeded", None, 0
                elif only_failed and item.status not in {"failed", "pending"}:
                    status, error, extra_failures = "skipped", None, 0
                    self._plans.update_item_status(
                        item.id, status, error, self._clock()
                    )
                else:
                    status, error, extra_failures = self._execute_item(
                        plan, item, storage, root_path, destination.id, dir_lock
                    )
                    self._plans.update_item_status(
                        item.id, status, error, self._clock()
                    )
            except Exception as exc:
                with state_lock:
                    errors.append(exc)
                cancel_event.set()
                return

            with state_lock:
                counts[status] += 1
                counts["done"] += 1
                optional_failures += extra_failures
                done = counts["done"]
                failed = counts["failed"]
            if progress is not None:
                progress(done, total, failed)

        max_workers = max(1, min(workers, len(plan.items)))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(run_item, item) for item in plan.items]
            for future in futures:
                future.result()

        if errors:
            self._plans.transition_status(
                plan_id, ["executing"], "failed", self._clock(), executed=True
            )
            raise errors[0]
        if cancel_requested.is_set():
            self._plans.transition_status(
                plan_id, ["executing"], "canceled", self._clock(), executed=True
            )
            return ExecutionSummary(
                plan_id=plan_id,
                status="canceled",
                succeeded=counts["succeeded"],
                skipped=counts["skipped"],
                failed=counts["failed"],
            )

        if counts["failed"] == 0 and optional_failures == 0:
            final = "completed"
        elif counts["succeeded"] > 0:
            final = "partial"
        else:
            final = "failed"
        self._plans.transition_status(
            plan_id, ["executing"], final, self._clock(), executed=True
        )
        return ExecutionSummary(
            plan_id=plan_id,
            status=final,
            succeeded=counts["succeeded"],
            skipped=counts["skipped"],
            failed=counts["failed"],
        )

    def _execute_item(
        self,
        plan: Plan,
        item: PlanItem,
        storage: StorageBackend,
        root_path: str,
        endpoint_id: int,
        dir_lock: threading.Lock,
    ) -> tuple[str, str | None, int]:
        sidecar = item.sidecars.get("strm")
        if not isinstance(sidecar, dict):
            return "skipped", "缺少镜像变更", 0
        raw_changes = sidecar.get("changes")
        if not isinstance(raw_changes, list) or not raw_changes:
            return "skipped", "没有需要执行的镜像变更", 0
        changes = [change for change in raw_changes if isinstance(change, dict)]
        if not changes:
            return "failed", "镜像变更格式无效", 0
        primary = next(
            (change for change in changes if change.get("kind") == "strm"),
            changes[0],
        )
        ordered = [primary] + [change for change in changes if change is not primary]
        primary_status = "pending"
        failed_optional = 0
        deleted: list[str] = []
        for change in ordered:
            if change is not primary and primary_status in {"failed", "conflict"}:
                change["status"] = "skipped"
                continue
            status = self._apply_change(
                plan,
                item,
                storage,
                root_path,
                endpoint_id,
                dir_lock,
                change,
                deleted,
            )
            change["status"] = status
            if change is primary:
                primary_status = status
            elif status == "failed":
                failed_optional += 1
        self._plans.update_item_sidecars(item.id, item.sidecars, self._clock())
        self._cleanup_empty_dirs(
            plan, item, storage, root_path, endpoint_id, dir_lock, deleted
        )
        if primary_status == "failed":
            return "failed", "主镜像产物写入失败", failed_optional
        if primary_status == "conflict":
            return "skipped", "主镜像产物未写入", failed_optional
        if primary_status == "skipped":
            return "skipped", "主镜像产物已存在或跳过", failed_optional
        error = f"部分产物失败: {failed_optional}" if failed_optional else None
        return "succeeded", error, failed_optional

    def _apply_change(
        self,
        plan: Plan,
        item: PlanItem,
        storage: StorageBackend,
        root_path: str,
        endpoint_id: int,
        dir_lock: threading.Lock,
        change: dict[str, object],
        deleted: list[str],
    ) -> str:
        kind = change.get("kind")
        change_type = change.get("change")
        dst = change.get("dst")
        if (
            not isinstance(kind, str)
            or not isinstance(change_type, str)
            or not isinstance(dst, str)
        ):
            return "failed"
        if change_type == "conflict":
            return "conflict"
        if change_type == "create":
            self._ensure_dirs(
                plan, item, storage, root_path, endpoint_id, dir_lock, dst
            )
            content = change.get("content")
            source_url = change.get("source_url")
            if kind in _TEXT_KINDS:
                if not isinstance(content, str):
                    return "failed"
                try:
                    upload_bytes(
                        storage, dst, content.encode("utf-8"), overwrite=False
                    )
                except FileExistsError:
                    return "conflict"
                except Exception:
                    return "failed"
                content_sha = text_sha256(content)
                content_text: str | None = content
                image_url: str | None = None
            else:
                if not isinstance(source_url, str) or self._image_fetcher is None:
                    return "failed"
                try:
                    upload_image_file(
                        self._image_fetcher,
                        storage,
                        source_url,
                        dst,
                        overwrite=False,
                    )
                except FileExistsError:
                    return "conflict"
                except Exception:
                    return "failed"
                content_sha = None
                content_text = None
                image_url = source_url
            try:
                entry = storage.stat(dst)
            except Exception:
                return "failed"
            self._artifacts.upsert(
                library_id=plan.library_id,
                endpoint_id=endpoint_id,
                series_id=item.series_id,
                kind=kind,
                source_path=item.src_path,
                dst_path=dst,
                content_sha256=content_sha,
                content_text=content_text,
                source_url=image_url,
                size_bytes=entry.size_bytes,
                mtime_ms=entry.mtime_ms,
                state="active",
                now_ms=self._clock(),
            )
            self._record(
                plan,
                item,
                endpoint_id,
                op_type="upload",
                dst=dst,
                size=entry.size_bytes,
                mtime=entry.mtime_ms,
                created_object=True,
            )
            return "succeeded"

        previous_size = change.get("previous_size_bytes")
        previous_mtime = change.get("previous_mtime_ms")
        if change_type == "update":
            if not self._matches_previous(
                storage, dst, previous_size, previous_mtime
            ):
                return "conflict"
            content = change.get("content")
            if not isinstance(content, str):
                return "failed"
            try:
                upload_bytes(storage, dst, content.encode("utf-8"), overwrite=True)
            except Exception:
                return "failed"
            try:
                entry = storage.stat(dst)
            except Exception:
                return "failed"
            artifact = self._artifacts.get_by_dst(plan.library_id, dst)
            if artifact is not None:
                self._artifacts.update_content(
                    artifact.id,
                    content_sha256=text_sha256(content),
                    content_text=content,
                    source_url=None,
                    size_bytes=entry.size_bytes,
                    mtime_ms=entry.mtime_ms,
                    now_ms=self._clock(),
                )
            self._record(
                plan,
                item,
                endpoint_id,
                op_type="upload",
                dst=dst,
                size=entry.size_bytes,
                mtime=entry.mtime_ms,
                created_object=False,
            )
            return "succeeded"

        if change_type == "delete":
            if not self._matches_previous(
                storage, dst, previous_size, previous_mtime, allow_missing=True
            ):
                return "conflict"
            try:
                storage.delete(dst)
            except FileNotFoundError:
                pass
            except Exception:
                return "failed"
            artifact = self._artifacts.get_by_dst(plan.library_id, dst)
            if artifact is not None:
                self._artifacts.set_state(artifact.id, "deleted", self._clock())
            self._record(
                plan,
                item,
                endpoint_id,
                op_type="delete",
                dst=dst,
                size=None,
                mtime=None,
                created_object=False,
            )
            deleted.append(dst)
            return "succeeded"
        return "failed"

    def _matches_previous(
        self,
        storage: StorageBackend,
        dst: str,
        previous_size: object,
        previous_mtime: object,
        *,
        allow_missing: bool = False,
    ) -> bool:
        try:
            entry = storage.stat(dst)
        except FileNotFoundError:
            return allow_missing
        except Exception:
            return False
        if isinstance(previous_size, int) and entry.size_bytes != previous_size:
            return False
        return not (
            isinstance(previous_mtime, int) and entry.mtime_ms != previous_mtime
        )

    def _ensure_dirs(
        self,
        plan: Plan,
        item: PlanItem,
        storage: StorageBackend,
        root_path: str,
        endpoint_id: int,
        dir_lock: threading.Lock,
        dst: str,
    ) -> None:
        root = PurePosixPath(root_path)
        try:
            relative = PurePosixPath(dst).parent.relative_to(root)
        except ValueError as exc:
            raise StorageError("目标路径超出镜像根") from exc
        with dir_lock:
            if not storage.exists(str(root)):
                storage.mkdir(str(root), exist_ok=True)
                self._record(
                    plan,
                    item,
                    endpoint_id,
                    op_type="mkdir",
                    dst=str(root),
                    size=None,
                    mtime=None,
                    created_object=True,
                )
            current = root
            for part in relative.parts:
                current = current / part
                if not storage.exists(str(current)):
                    storage.mkdir(str(current), exist_ok=True)
                    self._record(
                        plan,
                        item,
                        endpoint_id,
                        op_type="mkdir",
                        dst=str(current),
                        size=None,
                        mtime=None,
                        created_object=True,
                    )

    def _cleanup_empty_dirs(
        self,
        plan: Plan,
        item: PlanItem,
        storage: StorageBackend,
        root_path: str,
        endpoint_id: int,
        dir_lock: threading.Lock,
        deleted: list[str],
    ) -> None:
        root = PurePosixPath(root_path)
        candidates: set[str] = set()
        for path in deleted:
            parent = PurePosixPath(path).parent
            while parent != root and root in parent.parents:
                candidates.add(str(parent))
                parent = parent.parent
        with dir_lock:
            for directory in sorted(candidates, key=len, reverse=True):
                try:
                    if storage.is_dir_empty(directory):
                        storage.delete(directory)
                        self._record(
                            plan,
                            item,
                            endpoint_id,
                            op_type="rmdir",
                            dst=directory,
                            size=None,
                            mtime=None,
                            created_object=True,
                        )
                except Exception:
                    continue

    def _record(
        self,
        plan: Plan,
        item: PlanItem,
        endpoint_id: int,
        *,
        op_type: str,
        dst: str | None,
        size: int | None,
        mtime: int | None,
        created_object: bool,
    ) -> None:
        self._operations.append(
            plan_id=plan.id,
            plan_item_id=item.id,
            endpoint_id=endpoint_id,
            seq=self._operations.next_seq(item.id),
            op_type=op_type,
            src_path=None,
            dst_path=dst,
            size_bytes=size,
            mtime_ms=mtime,
            created_object=created_object,
            status="succeeded",
            error_message=None,
            now_ms=self._clock(),
        )
