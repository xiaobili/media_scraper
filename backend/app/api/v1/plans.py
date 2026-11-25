from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import (
    CsrfDep,
    SessionDep,
    get_execute_service,
    get_plan_service,
    get_undo_service,
)
from app.api.envelope import ApiResponse
from app.api.schemas.plans import (
    ExecutionSummaryOut,
    PlanCreateRequest,
    PlanOut,
)
from app.application.execute_service import ExecuteService
from app.application.plan_service import PlanService
from app.application.undo_service import UndoService

router = APIRouter(prefix="/api/v1", tags=["plans"])


@router.post("/libraries/{library_id}/plans", response_model=ApiResponse[PlanOut])
def create_plan(
    library_id: int,
    payload: PlanCreateRequest,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[PlanService, Depends(get_plan_service)],
) -> ApiResponse[PlanOut]:
    plan = service.build(library_id, payload.mode)
    return ApiResponse(data=PlanOut.from_domain(plan))


@router.get("/libraries/{library_id}/plans", response_model=ApiResponse[list[PlanOut]])
def list_plans(
    library_id: int,
    _session: SessionDep,
    service: Annotated[PlanService, Depends(get_plan_service)],
) -> ApiResponse[list[PlanOut]]:
    return ApiResponse(
        data=[PlanOut.from_domain(plan) for plan in service.list_by_library(library_id)]
    )


@router.get("/plans/{plan_id}", response_model=ApiResponse[PlanOut])
def get_plan(
    plan_id: int,
    _session: SessionDep,
    service: Annotated[PlanService, Depends(get_plan_service)],
) -> ApiResponse[PlanOut]:
    return ApiResponse(data=PlanOut.from_domain(service.get(plan_id)))


@router.post("/plans/{plan_id}/confirm", response_model=ApiResponse[PlanOut])
def confirm_plan(
    plan_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[PlanService, Depends(get_plan_service)],
) -> ApiResponse[PlanOut]:
    return ApiResponse(data=PlanOut.from_domain(service.confirm(plan_id)))


@router.post("/plans/{plan_id}/execute", response_model=ApiResponse[ExecutionSummaryOut])
def execute_plan(
    plan_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[ExecuteService, Depends(get_execute_service)],
) -> ApiResponse[ExecutionSummaryOut]:
    summary = service.execute(plan_id)
    return ApiResponse(data=ExecutionSummaryOut.from_summary(summary))


@router.post("/plans/{plan_id}/undo", response_model=ApiResponse[ExecutionSummaryOut])
def undo_plan(
    plan_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[UndoService, Depends(get_undo_service)],
) -> ApiResponse[ExecutionSummaryOut]:
    summary = service.undo(plan_id)
    return ApiResponse(data=ExecutionSummaryOut.from_summary(summary))
