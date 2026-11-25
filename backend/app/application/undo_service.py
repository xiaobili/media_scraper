from __future__ import annotations

from collections.abc import Callable

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.operations import OperationRepository
from app.adapters.db.repositories.plans import PlanRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.storage.base import StorageBackend
from app.adapters.storage.factory import StorageFactory
from app.application.dto import ExecutionSummary
from app.clock import now_ms
from app.domain.models.library import Library
from app.domain.models.operation import Operation
from app.domain.models.plan import NewPlanItem, Plan, PlanItem
from app.errors import Conflict, NotFound, PermissionDenied, StorageError, ValidationError


def _reverse_operation_type(op_type: str) -> str:
    if op_type == "upload":
        return "delete"
    if op_type == "mkdir":
        return "rmdir"
    if op_type in {"rename", "move"}:
        return op_type
    return "delete"


class UndoService:
    def __init__(
        self,
        plans: PlanRepository,
        operations: OperationRepository,
        sources: SourceEndpointRepository,
        libraries: LibraryRepository,
        storage_factory: StorageFactory,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._plans = plans
        self._operations = operations
        self._sources = sources
        self._libraries = libraries
        self._storage_factory = storage_factory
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
        if plan.kind != "apply":
            raise ValidationError("只能撤销 apply 计划")
        if plan.status not in {"completed", "partial"}:
            raise Conflict("只有已完成或部分成功的计划可以撤销")
        library, storage = self._storage_for(plan.library_id)
        operations_by_item: dict[int, list[Operation]] = {}
        for operation in self._operations.list_by_plan(plan.id):
            if operation.status == "succeeded":
                operations_by_item.setdefault(operation.plan_item_id, []).append(operation)
        undoable = [item for item in plan.items if item.id in operations_by_item]
        if not undoable:
            raise Conflict("没有可撤销的条目")

        now = self._clock()
        original_status = plan.status
        if not self._plans.transition_status(
            plan.id, ["completed", "partial"], "undoing", now
        ):
            raise Conflict("计划正在撤销或状态不允许撤销")

        try:
            undo_plan = self._plans.create(
                library_id=plan.library_id,
                kind="undo",
                mode=plan.mode,
                undo_of_plan_id=plan.id,
                summary={"items": len(undoable)},
                items=[
                    NewPlanItem(
                        media_file_id=item.media_file_id,
                        action="undo",
                        src_path=item.dst_path or "",
                        dst_path=item.src_path or "",
                        sidecars={},
                        expected_size_bytes=None,
                        expected_mtime_ms=None,
                    )
                    for item in undoable
                ],
                now_ms=now,
            )
            self._plans.update_status(undo_plan.id, "executing", now)
            undo_items = {item.media_file_id: item for item in undo_plan.items}

            succeeded = skipped = failed = 0
            total = len(undoable)
            for index, original in enumerate(undoable, start=1):
                if should_cancel is not None and should_cancel():
                    self._plans.transition_status(
                        undo_plan.id,
                        ["executing"],
                        "canceled",
                        self._clock(),
                        executed=True,
                    )
                    self._plans.transition_status(
                        plan.id, ["undoing"], original_status, self._clock()
                    )
                    return ExecutionSummary(
                        plan_id=undo_plan.id,
                        status="canceled",
                        succeeded=succeeded,
                        skipped=skipped,
                        failed=failed,
                    )
                undo_item = undo_items.get(original.media_file_id)
                if undo_item is None:
                    skipped += 1
                else:
                    status, error = self._undo_item(
                        storage, undo_plan, undo_item, original, library
                    )
                    self._plans.update_item_status(
                        undo_item.id, status, error, self._clock()
                    )
                    if status == "succeeded":
                        succeeded += 1
                    elif status == "skipped":
                        skipped += 1
                    else:
                        failed += 1
                if progress is not None:
                    progress(index, total, failed)

            if failed == 0:
                final = "completed"
            elif succeeded > 0:
                final = "partial"
            else:
                final = "failed"
            self._plans.transition_status(
                undo_plan.id, ["executing"], final, self._clock(), executed=True
            )
            if final == "completed":
                self._plans.transition_status(
                    plan.id, ["undoing"], "undone", self._clock(), undone=True
                )
            else:
                self._plans.transition_status(
                    plan.id, ["undoing"], original_status, self._clock()
                )
        except Exception:
            self._plans.transition_status(
                plan.id, ["undoing"], original_status, self._clock()
            )
            raise
        return ExecutionSummary(
            plan_id=undo_plan.id,
            status=final,
            succeeded=succeeded,
            skipped=skipped,
            failed=failed,
        )

    def _undo_item(
        self,
        storage: StorageBackend,
        undo_plan: Plan,
        undo_item: PlanItem,
        original: PlanItem,
        library: Library,
    ) -> tuple[str, str | None]:
        operations = self._operations.list_by_item(original.id)
        applied = [op for op in operations if op.status == "succeeded"]
        if not applied:
            return "skipped", "没有可撤销的操作记录"
        errors: list[str] = []
        for operation in reversed(applied):
            try:
                self._undo_operation(
                    storage, undo_plan, undo_item, operation, library
                )
            except FileNotFoundError:
                # Already gone; the desired end state is satisfied.
                continue
            except Exception as exc:
                errors.append(str(exc))
                self._record(
                    undo_plan,
                    undo_item,
                    library,
                    op_type=_reverse_operation_type(operation.op_type),
                    src=operation.dst_path,
                    dst=operation.src_path if operation.op_type != "upload" else None,
                    size=None,
                    mtime=None,
                    created_object=False,
                    status="failed",
                    error_message=str(exc),
                )
        if errors:
            return "failed", "; ".join(errors)
        return "succeeded", None

    def _undo_operation(
        self,
        storage: StorageBackend,
        undo_plan: Plan,
        undo_item: PlanItem,
        operation: Operation,
        library: Library,
    ) -> None:
        if operation.op_type == "upload" and operation.created_object:
            target = operation.dst_path
            if target is None:
                return
            entry = storage.stat(target)
            if operation.size_bytes is not None and entry.size_bytes != operation.size_bytes:
                raise StorageError("目标文件大小已变化，拒绝撤销")
            if operation.mtime_ms is not None and entry.mtime_ms != operation.mtime_ms:
                raise StorageError("目标文件修改时间已变化，拒绝撤销")
            storage.delete(target)
            self._record(
                undo_plan,
                undo_item,
                library,
                op_type="delete",
                src=target,
                dst=None,
                size=entry.size_bytes,
                mtime=entry.mtime_ms,
                created_object=False,
            )
            return

        if operation.op_type in {"rename", "move"}:
            if operation.src_path is None or operation.dst_path is None:
                return
            entry = storage.stat(operation.dst_path)
            if operation.size_bytes is not None and entry.size_bytes != operation.size_bytes:
                raise StorageError("目标文件大小已变化，拒绝撤销")
            if operation.mtime_ms is not None and entry.mtime_ms != operation.mtime_ms:
                raise StorageError("目标文件修改时间已变化，拒绝撤销")
            storage.rename(operation.dst_path, operation.src_path, overwrite=False)
            self._record(
                undo_plan,
                undo_item,
                library,
                op_type=operation.op_type,
                src=operation.dst_path,
                dst=operation.src_path,
                size=entry.size_bytes,
                mtime=entry.mtime_ms,
                created_object=False,
            )
            return

        if operation.op_type == "mkdir" and operation.created_object:
            target = operation.dst_path
            if target is None or not storage.exists(target):
                return
            if not storage.is_dir_empty(target):
                return
            try:
                storage.delete(target)
            except OSError:
                return
            self._record(
                undo_plan,
                undo_item,
                library,
                op_type="rmdir",
                src=target,
                dst=None,
                size=None,
                mtime=None,
                created_object=False,
            )

    def _record(
        self,
        undo_plan: Plan,
        undo_item: PlanItem,
        library: Library,
        *,
        op_type: str,
        src: str | None,
        dst: str | None,
        size: int | None,
        mtime: int | None,
        created_object: bool,
        status: str = "succeeded",
        error_message: str | None = None,
    ) -> None:
        self._operations.append(
            plan_id=undo_plan.id,
            plan_item_id=undo_item.id,
            endpoint_id=library.endpoint_id,
            seq=self._operations.next_seq(undo_item.id),
            op_type=op_type,
            src_path=src,
            dst_path=dst,
            size_bytes=size,
            mtime_ms=mtime,
            created_object=created_object,
            status=status,
            error_message=error_message,
            now_ms=self._clock(),
        )

    def _storage_for(self, library_id: int) -> tuple[Library, StorageBackend]:
        library = self._libraries.get(library_id)
        if library is None:
            raise NotFound("媒体库不存在")
        source = self._sources.get(library.endpoint_id)
        if source is None:
            raise NotFound("媒体源端点不存在")
        if not source.writable or not source.capabilities.can_write:
            raise PermissionDenied("媒体库为只读，不能撤销")
        return library, self._storage_factory.for_source(source)
