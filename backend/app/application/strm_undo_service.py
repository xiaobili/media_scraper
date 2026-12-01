from __future__ import annotations

import threading
from collections.abc import Callable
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
from app.domain.models.plan import NewPlanItem, Plan, PlanItem
from app.domain.services.strm_reconcile import text_sha256
from app.errors import (
    Conflict,
    NotFound,
    PermissionDenied,
    StorageError,
    ValidationError,
)

_TEXT_KINDS = {"strm", "episode_nfo", "series_nfo"}


class StrmUndoService:
    def __init__(
        self,
        plans: PlanRepository,
        operations: OperationRepository,
        sources: SourceEndpointRepository,
        libraries: LibraryRepository,
        artifacts: StrmArtifactRepository,
        storage_factory: StorageFactory,
        image_fetcher: ImageFetcher | None = None,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._plans = plans
        self._operations = operations
        self._sources = sources
        self._libraries = libraries
        self._artifacts = artifacts
        self._storage_factory = storage_factory
        self._image_fetcher = image_fetcher
        self._clock = clock

    def undo(
        self,
        plan_id: int,
        progress: Callable[[int, int, int], None] | None = None,
        should_cancel: Callable[[], bool] | None = None,
    ) -> ExecutionSummary:
        plan = self._plans.get(plan_id)
        if plan is None:
            raise NotFound("执行计划不存在")
        if plan.kind != "strm":
            raise ValidationError("只能撤销 STRM 计划")
        if plan.status not in {"completed", "partial"}:
            raise Conflict("计划状态不允许撤销")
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
            raise PermissionDenied("镜像目标端点为只读，不能撤销")
        storage = self._storage_factory.for_source(destination)

        undoable = self._undoable_items(plan)
        if not undoable:
            raise Conflict("没有可撤销的条目")
        original_status = plan.status
        now = self._clock()
        if not self._plans.transition_status(
            plan_id, ["completed", "partial"], "undoing", now
        ):
            raise Conflict("计划状态不允许撤销")

        undo_plan: Plan | None = None
        try:
            undo_plan = self._plans.create(
                library_id=plan.library_id,
                kind="undo",
                mode=plan.mode,
                undo_of_plan_id=plan_id,
                summary={"items": len(undoable), "strm": summary_config},
                items=undoable,
                now_ms=now,
            )
            self._plans.update_status(undo_plan.id, "executing", now)

            counts = {"succeeded": 0, "skipped": 0, "failed": 0}
            dir_lock = threading.Lock()
            canceled = False
            total = len(undo_plan.items)
            for index, item in enumerate(undo_plan.items, start=1):
                if should_cancel is not None and should_cancel():
                    canceled = True
                    break
                status = self._undo_item(
                    undo_plan,
                    item,
                    storage,
                    root_path,
                    endpoint_id,
                    dir_lock,
                )
                self._plans.update_item_status(
                    item.id, status, None, self._clock()
                )
                counts[status] += 1
                if progress is not None:
                    progress(index, total, counts["failed"])

            if canceled:
                final = "canceled"
            elif counts["failed"] and counts["succeeded"]:
                final = "partial"
            elif counts["failed"]:
                final = "failed"
            elif counts["skipped"]:
                final = "partial"
            else:
                final = "completed"
            self._plans.update_status(undo_plan.id, final, self._clock())
            if final == "completed":
                self._plans.update_status(
                    plan_id, "undone", self._clock(), undone=True
                )
            elif final == "partial":
                self._plans.update_status(
                    plan_id, "partially_undone", self._clock(), undone=True
                )
            else:
                self._plans.update_status(
                    plan_id, original_status, self._clock()
                )
            return ExecutionSummary(
                plan_id=undo_plan.id,
                status=final,
                succeeded=counts["succeeded"],
                skipped=counts["skipped"],
                failed=counts["failed"],
            )
        except Exception:
            if undo_plan is not None:
                self._plans.update_status(undo_plan.id, "failed", self._clock())
            self._plans.transition_status(
                plan_id, ["undoing"], original_status, self._clock()
            )
            raise

    def _undoable_items(self, plan: Plan) -> list[NewPlanItem]:
        items: list[NewPlanItem] = []
        for item in plan.items:
            sidecar = item.sidecars.get("strm")
            if not isinstance(sidecar, dict):
                continue
            raw_changes = sidecar.get("changes")
            if not isinstance(raw_changes, list):
                continue
            reverse: list[dict[str, object]] = []
            for change in raw_changes:
                if not isinstance(change, dict):
                    continue
                if change.get("status") != "succeeded":
                    continue
                change_type = change.get("change")
                dst = change.get("dst")
                kind = change.get("kind")
                if not isinstance(dst, str) or not isinstance(kind, str):
                    continue
                if change_type == "create":
                    reverse.append(
                        {"kind": kind, "change": "delete", "dst": dst,
                         "status": "pending"}
                    )
                elif change_type == "update":
                    previous = change.get("previous_content")
                    if isinstance(previous, str):
                        reverse.append(
                            {
                                "kind": kind,
                                "change": "update",
                                "dst": dst,
                                "content": previous,
                                "status": "pending",
                            }
                        )
                elif change_type == "delete":
                    reverse.append(
                        {
                            "kind": kind,
                            "change": "recreate",
                            "dst": dst,
                            "content": change.get("content"),
                            "source_url": change.get("source_url"),
                            "status": "pending",
                        }
                    )
            if not reverse:
                continue
            items.append(
                NewPlanItem(
                    media_file_id=item.media_file_id,
                    action="undo",
                    src_path=item.dst_path or "",
                    dst_path=item.dst_path or "",
                    sidecars={"strm": {"url": None, "changes": reverse}},
                    expected_size_bytes=None,
                    expected_mtime_ms=None,
                )
            )
        return items

    def _undo_item(
        self,
        plan: Plan,
        item: PlanItem,
        storage: StorageBackend,
        root_path: str,
        endpoint_id: int,
        dir_lock: threading.Lock,
    ) -> str:
        sidecar = item.sidecars.get("strm")
        if not isinstance(sidecar, dict):
            return "failed"
        raw_changes = sidecar.get("changes")
        if not isinstance(raw_changes, list):
            return "failed"
        had_failed = False
        had_skipped = False
        deleted: list[str] = []
        for change in raw_changes:
            if not isinstance(change, dict):
                continue
            status = self._apply_undo_change(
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
            if status == "failed":
                had_failed = True
            elif status == "skipped":
                had_skipped = True
        self._plans.update_item_sidecars(item.id, item.sidecars, self._clock())
        self._cleanup_empty_dirs(
            plan, item, storage, root_path, endpoint_id, dir_lock, deleted
        )
        if had_failed:
            return "failed"
        if had_skipped:
            return "skipped"
        return "succeeded"

    def _apply_undo_change(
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
        artifact = self._artifacts.get_by_dst(plan.library_id, dst)
        if change_type == "delete":
            if artifact is None:
                return "skipped"
            if not self._current_matches(
                storage, dst, artifact.size_bytes, artifact.mtime_ms
            ):
                return "skipped"
            try:
                storage.delete(dst)
            except FileNotFoundError:
                pass
            except Exception:
                return "failed"
            self._artifacts.set_state(artifact.id, "deleted", self._clock())
            self._record(
                plan, item, endpoint_id, "delete", dst, None, None, False
            )
            deleted.append(dst)
            return "succeeded"

        if change_type == "update":
            if artifact is None:
                return "skipped"
            if not self._current_matches(
                storage, dst, artifact.size_bytes, artifact.mtime_ms
            ):
                return "skipped"
            content = change.get("content")
            if not isinstance(content, str):
                return "failed"
            self._ensure_dirs(
                plan, item, storage, root_path, endpoint_id, dir_lock, dst
            )
            try:
                upload_bytes(storage, dst, content.encode("utf-8"), overwrite=True)
                entry = storage.stat(dst)
            except Exception:
                return "failed"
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
                "upload",
                dst,
                entry.size_bytes,
                entry.mtime_ms,
                False,
            )
            return "succeeded"

        if change_type == "recreate":
            if storage.exists(dst):
                return "skipped"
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
                    return "skipped"
                except Exception:
                    return "failed"
                content_sha: str | None = text_sha256(content)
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
                    return "skipped"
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
                "upload",
                dst,
                entry.size_bytes,
                entry.mtime_ms,
                True,
            )
            return "succeeded"
        return "failed"

    def _current_matches(
        self,
        storage: StorageBackend,
        dst: str,
        size: int | None,
        mtime: int | None,
    ) -> bool:
        try:
            entry = storage.stat(dst)
        except FileNotFoundError:
            return False
        except Exception:
            return False
        if size is not None and entry.size_bytes != size:
            return False
        return mtime is None or entry.mtime_ms == mtime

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
                    "mkdir",
                    str(root),
                    None,
                    None,
                    True,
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
                        "mkdir",
                        str(current),
                        None,
                        None,
                        True,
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
                            "rmdir",
                            directory,
                            None,
                            None,
                            True,
                        )
                except Exception:
                    continue

    def _record(
        self,
        plan: Plan,
        item: PlanItem,
        endpoint_id: int,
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
