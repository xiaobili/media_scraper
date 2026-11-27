from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import (
    CsrfDep,
    SessionDep,
    get_plan_service,
    get_task_service,
)
from app.api.envelope import ApiResponse, PagedData
from app.api.schemas.enums import PlanStatus
from app.api.schemas.plans import (
    PlanCreateRequest,
    PlanOut,
    PlanSummaryOut,
)
from app.api.schemas.tasks import TaskOut
from app.application.plan_service import PlanService
from app.application.task_service import TaskService

router = APIRouter(prefix="/api/v1", tags=["plans"])


@router.get("/plans", response_model=ApiResponse[PagedData[PlanSummaryOut]])
def list_all_plans(
    _session: SessionDep,
    service: Annotated[PlanService, Depends(get_plan_service)],
    library_id: int | None = None,
    status: PlanStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> ApiResponse[PagedData[PlanSummaryOut]]:
    plans, total = service.list_page(
        library_id=library_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        data=PagedData(
            items=[PlanSummaryOut.from_domain(plan) for plan in plans],
            total=total,
            page=page,
            page_size=page_size,
        )
    )


@router.post("/libraries/{library_id}/plans", response_model=ApiResponse[TaskOut])
def create_plan(
    library_id: int,
    payload: PlanCreateRequest,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    task = service.enqueue_plan(library_id, payload.mode, payload.series_ids)
    return ApiResponse(data=TaskOut.from_domain(task))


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


@router.post("/plans/{plan_id}/execute", response_model=ApiResponse[TaskOut])
def execute_plan(
    plan_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    task = service.enqueue_execute(plan_id)
    return ApiResponse(data=TaskOut.from_domain(task))


@router.post("/plans/{plan_id}/undo", response_model=ApiResponse[TaskOut])
def undo_plan(
    plan_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    task = service.enqueue_undo(plan_id)
    return ApiResponse(data=TaskOut.from_domain(task))


@router.post(
    "/plans/{plan_id}/retry-failed",
    response_model=ApiResponse[TaskOut],
)
def retry_failed_plan_items(
    plan_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    task = service.enqueue_retry_failed(plan_id)
    return ApiResponse(data=TaskOut.from_domain(task))
