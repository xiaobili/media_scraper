from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CsrfDep, SessionDep, get_source_service
from app.api.envelope import ApiResponse
from app.api.schemas.filesystem import EntryOut
from app.api.schemas.sources import (
    CapabilitiesOut,
    PreflightOut,
    PreflightRequest,
    SourceCreate,
    SourceOut,
    SourceTestOut,
    SourceUpdate,
    StrmTestOut,
    StrmTestRequest,
)
from app.application.source_service import SourceService

router = APIRouter(prefix="/api/v1", tags=["sources"])


@router.get("/sources", response_model=ApiResponse[list[SourceOut]])
def list_sources(
    _session: SessionDep,
    service: Annotated[SourceService, Depends(get_source_service)],
) -> ApiResponse[list[SourceOut]]:
    return ApiResponse(data=[SourceOut.from_domain(source) for source in service.list_all()])


@router.post("/sources", response_model=ApiResponse[SourceOut])
def create_source(
    payload: SourceCreate,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[SourceService, Depends(get_source_service)],
) -> ApiResponse[SourceOut]:
    source = service.create(**payload.model_dump())
    return ApiResponse(data=SourceOut.from_domain(source))


@router.get("/sources/{source_id}", response_model=ApiResponse[SourceOut])
def get_source(
    source_id: int,
    _session: SessionDep,
    service: Annotated[SourceService, Depends(get_source_service)],
) -> ApiResponse[SourceOut]:
    return ApiResponse(data=SourceOut.from_domain(service.get(source_id)))


@router.get("/sources/{source_id}/entries", response_model=ApiResponse[list[EntryOut]])
def browse_source(
    source_id: int,
    _session: SessionDep,
    service: Annotated[SourceService, Depends(get_source_service)],
    path: str | None = None,
    dirs_only: bool = True,
) -> ApiResponse[list[EntryOut]]:
    entries = service.browse(source_id, path, dirs_only=dirs_only)
    return ApiResponse(data=[EntryOut.from_entry(entry) for entry in entries])


@router.patch("/sources/{source_id}", response_model=ApiResponse[SourceOut])
def update_source(
    source_id: int,
    payload: SourceUpdate,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[SourceService, Depends(get_source_service)],
) -> ApiResponse[SourceOut]:
    source = service.update(source_id, **payload.model_dump(exclude_unset=True))
    return ApiResponse(data=SourceOut.from_domain(source))


@router.delete("/sources/{source_id}", response_model=ApiResponse[dict[str, bool]])
def delete_source(
    source_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[SourceService, Depends(get_source_service)],
) -> ApiResponse[dict[str, bool]]:
    service.delete(source_id)
    return ApiResponse(data={"ok": True})


@router.post("/sources/{source_id}/test", response_model=ApiResponse[SourceTestOut])
def test_source(
    source_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[SourceService, Depends(get_source_service)],
) -> ApiResponse[SourceTestOut]:
    result = service.test_connection(source_id)
    return ApiResponse(
        data=SourceTestOut(
            ok=result.ok,
            message=result.message,
            capabilities=CapabilitiesOut.from_capabilities(result.capabilities),
        )
    )


@router.post("/sources/{source_id}/strm-test", response_model=ApiResponse[StrmTestOut])
def test_strm_source(
    source_id: int,
    payload: StrmTestRequest,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[SourceService, Depends(get_source_service)],
) -> ApiResponse[StrmTestOut]:
    result = service.test_strm_url(source_id, payload.path)
    return ApiResponse(
        data=StrmTestOut(
            url=result.url,
            reachable=result.reachable,
            status_code=result.status_code,
            error=result.error,
        )
    )


@router.post("/sources/{source_id}/preflight", response_model=ApiResponse[PreflightOut])
def preflight_source(
    source_id: int,
    payload: PreflightRequest,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[SourceService, Depends(get_source_service)],
) -> ApiResponse[PreflightOut]:
    result = service.preflight(source_id, payload.root_path)
    return ApiResponse(
        data=PreflightOut(
            writable=result.writable,
            message=result.message,
            capabilities=CapabilitiesOut.from_capabilities(result.capabilities),
        )
    )
