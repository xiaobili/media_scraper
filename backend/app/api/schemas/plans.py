from __future__ import annotations

from typing import cast

from pydantic import BaseModel, ConfigDict

from app.api.schemas.base import OmitNoneModel
from app.api.schemas.enums import (
    PlanAction,
    PlanCreateMode,
    PlanItemStatus,
    PlanKind,
    PlanMode,
    PlanSeriesSidecarKind,
    PlanSeriesSidecarStatus,
    PlanStatus,
)
from app.application.dto import ExecutionSummary
from app.domain.models.plan import Plan, PlanItem, SeriesSidecar


class PlanCreateRequest(BaseModel):
    mode: PlanCreateMode
    series_ids: list[int] | None = None


class PlanSummary(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    items: int | None = None
    rename: int | None = None
    archive: int | None = None
    strm_create: int | None = None
    strm_update: int | None = None
    strm_delete: int | None = None
    conflicts: int | None = None
    artifacts: int | None = None


class PlanSidecarFile(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    dst: str
    season: int | None = None
    episode_start: int | None = None
    episode_end: int | None = None


class PlanSidecarImage(BaseModel):
    kind: str
    url: str
    dst: str


class PlanSidecars(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    episode_nfo: PlanSidecarFile | None = None
    series_nfo: PlanSidecarFile | None = None
    images: list[PlanSidecarImage] | None = None


class PlanSeriesSidecarOut(BaseModel):
    id: int
    series_id: int
    series_title: str
    folder_path: str
    kind: PlanSeriesSidecarKind
    dst: str
    url: str | None
    season: int | None
    status: PlanSeriesSidecarStatus
    error_message: str | None

    @classmethod
    def from_domain(cls, sidecar: SeriesSidecar) -> PlanSeriesSidecarOut:
        return cls(
            id=sidecar.id,
            series_id=sidecar.series_id,
            series_title=sidecar.series_title,
            folder_path=sidecar.folder_path,
            kind=cast(PlanSeriesSidecarKind, sidecar.kind),
            dst=sidecar.dst,
            url=sidecar.url,
            season=sidecar.season,
            status=cast(PlanSeriesSidecarStatus, sidecar.status),
            error_message=sidecar.error_message,
        )


class PlanItemOut(BaseModel):
    id: int
    media_file_id: int
    series_id: int | None
    series_title: str | None
    action: PlanAction
    src_path: str | None
    dst_path: str | None
    sidecars: PlanSidecars
    status: PlanItemStatus
    error_message: str | None

    @classmethod
    def from_domain(cls, item: PlanItem) -> PlanItemOut:
        return cls(
            id=item.id,
            media_file_id=item.media_file_id,
            series_id=item.series_id,
            series_title=item.series_title,
            action=cast(PlanAction, item.action),
            src_path=item.src_path,
            dst_path=item.dst_path,
            sidecars=PlanSidecars.model_validate(item.sidecars),
            status=cast(PlanItemStatus, item.status),
            error_message=item.error_message,
        )


class PlanOut(BaseModel):
    id: int
    library_id: int
    kind: PlanKind
    mode: PlanMode
    status: PlanStatus
    undo_of_plan_id: int | None
    summary: PlanSummary
    created_at_ms: int
    confirmed_at_ms: int | None
    executed_at_ms: int | None
    undone_at_ms: int | None
    items: list[PlanItemOut]
    series_sidecars: list[PlanSeriesSidecarOut]

    @classmethod
    def from_domain(cls, plan: Plan) -> PlanOut:
        return cls(
            id=plan.id,
            library_id=plan.library_id,
            kind=cast(PlanKind, plan.kind),
            mode=cast(PlanMode, plan.mode),
            status=cast(PlanStatus, plan.status),
            undo_of_plan_id=plan.undo_of_plan_id,
            summary=PlanSummary.model_validate(plan.summary),
            created_at_ms=plan.created_at_ms,
            confirmed_at_ms=plan.confirmed_at_ms,
            executed_at_ms=plan.executed_at_ms,
            undone_at_ms=plan.undone_at_ms,
            items=[PlanItemOut.from_domain(item) for item in plan.items],
            series_sidecars=[
                PlanSeriesSidecarOut.from_domain(sidecar)
                for sidecar in plan.series_sidecars
            ],
        )


class PlanSummaryOut(BaseModel):
    id: int
    library_id: int
    kind: PlanKind
    mode: PlanMode
    status: PlanStatus
    undo_of_plan_id: int | None
    summary: PlanSummary
    created_at_ms: int
    confirmed_at_ms: int | None
    executed_at_ms: int | None
    undone_at_ms: int | None

    @classmethod
    def from_domain(cls, plan: Plan) -> PlanSummaryOut:
        return cls(
            id=plan.id,
            library_id=plan.library_id,
            kind=cast(PlanKind, plan.kind),
            mode=cast(PlanMode, plan.mode),
            status=cast(PlanStatus, plan.status),
            undo_of_plan_id=plan.undo_of_plan_id,
            summary=PlanSummary.model_validate(plan.summary),
            created_at_ms=plan.created_at_ms,
            confirmed_at_ms=plan.confirmed_at_ms,
            executed_at_ms=plan.executed_at_ms,
            undone_at_ms=plan.undone_at_ms,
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
