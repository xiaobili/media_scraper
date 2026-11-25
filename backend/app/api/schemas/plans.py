from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.application.dto import ExecutionSummary
from app.domain.models.plan import Plan, PlanItem


class PlanCreateRequest(BaseModel):
    mode: Literal["rename_in_place", "archive"]


class PlanItemOut(BaseModel):
    id: int
    media_file_id: int
    action: str
    src_path: str | None
    dst_path: str | None
    sidecars: dict[str, object]
    status: str
    error_message: str | None

    @classmethod
    def from_domain(cls, item: PlanItem) -> PlanItemOut:
        return cls(
            id=item.id,
            media_file_id=item.media_file_id,
            action=item.action,
            src_path=item.src_path,
            dst_path=item.dst_path,
            sidecars=item.sidecars,
            status=item.status,
            error_message=item.error_message,
        )


class PlanOut(BaseModel):
    id: int
    library_id: int
    kind: str
    mode: str
    status: str
    undo_of_plan_id: int | None
    summary: dict[str, object]
    created_at_ms: int
    confirmed_at_ms: int | None
    executed_at_ms: int | None
    undone_at_ms: int | None
    items: list[PlanItemOut]

    @classmethod
    def from_domain(cls, plan: Plan) -> PlanOut:
        return cls(
            id=plan.id,
            library_id=plan.library_id,
            kind=plan.kind,
            mode=plan.mode,
            status=plan.status,
            undo_of_plan_id=plan.undo_of_plan_id,
            summary=plan.summary,
            created_at_ms=plan.created_at_ms,
            confirmed_at_ms=plan.confirmed_at_ms,
            executed_at_ms=plan.executed_at_ms,
            undone_at_ms=plan.undone_at_ms,
            items=[PlanItemOut.from_domain(item) for item in plan.items],
        )


class ExecutionSummaryOut(BaseModel):
    plan_id: int
    status: str
    succeeded: int
    skipped: int
    failed: int

    @classmethod
    def from_summary(cls, summary: ExecutionSummary) -> ExecutionSummaryOut:
        return cls(
            plan_id=summary.plan_id,
            status=summary.status,
            succeeded=summary.succeeded,
            skipped=summary.skipped,
            failed=summary.failed,
        )
