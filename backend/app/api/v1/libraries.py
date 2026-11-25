from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CsrfDep, SessionDep, get_library_service
from app.api.envelope import ApiResponse
from app.api.schemas.libraries import LibraryCreate, LibraryOut, LibraryUpdate
from app.application.library_service import LibraryService

router = APIRouter(prefix="/api/v1", tags=["libraries"])


@router.get("/libraries", response_model=ApiResponse[list[LibraryOut]])
def list_libraries(
    _session: SessionDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[list[LibraryOut]]:
    return ApiResponse(
        data=[LibraryOut.from_domain(library) for library in service.list_all()]
    )


@router.post("/libraries", response_model=ApiResponse[LibraryOut])
def create_library(
    payload: LibraryCreate,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[LibraryOut]:
    library = service.create(**payload.model_dump())
    return ApiResponse(data=LibraryOut.from_domain(library))


@router.get("/libraries/{library_id}", response_model=ApiResponse[LibraryOut])
def get_library(
    library_id: int,
    _session: SessionDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[LibraryOut]:
    return ApiResponse(data=LibraryOut.from_domain(service.get(library_id)))


@router.patch("/libraries/{library_id}", response_model=ApiResponse[LibraryOut])
def update_library(
    library_id: int,
    payload: LibraryUpdate,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[LibraryOut]:
    library = service.update(library_id, **payload.model_dump(exclude_unset=True))
    return ApiResponse(data=LibraryOut.from_domain(library))


@router.delete("/libraries/{library_id}", response_model=ApiResponse[dict[str, bool]])
def delete_library(
    library_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[dict[str, bool]]:
    service.delete(library_id)
    return ApiResponse(data={"ok": True})
