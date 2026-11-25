from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CsrfDep, SessionDep, get_task_service
from app.api.envelope import ApiResponse, PagedData
from app.api.schemas.tasks import ScanRequest, TaskOut
from app.application.task_service import TaskService

router = APIRouter(prefix="/api/v1", tags=["tasks"])


@router.post("/libraries/{library_id}/scan", response_model=ApiResponse[TaskOut])
def scan_library(
    library_id: int,
    payload: ScanRequest,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    task = service.enqueue_scan(
        library_id, payload.path or payload.sub_path, payload.full
    )
    return ApiResponse(data=TaskOut.from_domain(task))


@router.get("/tasks", response_model=ApiResponse[PagedData[TaskOut]])
def list_tasks(
    _session: SessionDep,
    service: Annotated[TaskService, Depends(get_task_service)],
    status: str | None = None,
    type: str | None = None,
    library_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> ApiResponse[PagedData[TaskOut]]:
    tasks, total = service.list_page(
        status=status,
        type=type,
        library_id=library_id,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        data=PagedData(
            items=[TaskOut.from_domain(task) for task in tasks],
            total=total,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/tasks/{task_id}", response_model=ApiResponse[TaskOut])
def get_task(
    task_id: int,
    _session: SessionDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    return ApiResponse(data=TaskOut.from_domain(service.get(task_id)))


@router.post("/tasks/{task_id}/cancel", response_model=ApiResponse[TaskOut])
def cancel_task(
    task_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    return ApiResponse(data=TaskOut.from_domain(service.cancel(task_id)))


@router.post("/tasks/{task_id}/retry", response_model=ApiResponse[TaskOut])
def retry_task(
    task_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    return ApiResponse(data=TaskOut.from_domain(service.retry(task_id)))
