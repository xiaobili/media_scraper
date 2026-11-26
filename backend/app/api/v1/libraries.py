from __future__ import annotations

from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends

from app.api.deps import (
    CsrfDep,
    SessionDep,
    get_library_preview_service,
    get_library_service,
)
from app.api.envelope import ApiResponse
from app.api.schemas.libraries import (
    ExclusionSampleOut,
    ExclusionsPreviewOut,
    ExclusionsPreviewRequest,
    LibraryCreate,
    LibraryOut,
    LibraryUpdate,
    TemplatePreviewOut,
    TemplatePreviewRequest,
)
from app.application.library_preview_service import LibraryPreviewService
from app.application.library_service import LibraryService
from app.domain.models.library import Library

router = APIRouter(prefix="/api/v1", tags=["libraries"])


def _drop_none(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: _drop_none(item)
            for key, item in value.items()
            if item is not None
        }
    return value


def _library_payload(payload: LibraryCreate | LibraryUpdate) -> dict[str, object]:
    data = payload.model_dump(exclude_unset=isinstance(payload, LibraryUpdate))
    for key in ("exclusions", "templates", "write_options"):
        value = data.get(key)
        if isinstance(value, dict):
            data[key] = _drop_none(value)
    return data


def _library_out(
    service: LibraryService,
    library: Library,
) -> LibraryOut:
    effective, reason = service.effective_writable(library)
    return LibraryOut.from_domain(
        library,
        stats=service.stats_for(library.id),
        effective_writable=effective,
        read_only_reason=reason,
    )


@router.get("/libraries", response_model=ApiResponse[list[LibraryOut]])
def list_libraries(
    _session: SessionDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[list[LibraryOut]]:
    stats_by_id = service.stats_all()
    output: list[LibraryOut] = []
    for library in service.list_all():
        effective, reason = service.effective_writable(library)
        output.append(
            LibraryOut.from_domain(
                library,
                stats=stats_by_id.get(library.id),
                effective_writable=effective,
                read_only_reason=reason,
            )
        )
    return ApiResponse(data=output)


@router.post("/libraries", response_model=ApiResponse[LibraryOut])
def create_library(
    payload: LibraryCreate,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[LibraryOut]:
    library = service.create(**cast(Any, _library_payload(payload)))
    return ApiResponse(data=_library_out(service, library))


@router.get("/libraries/{library_id}", response_model=ApiResponse[LibraryOut])
def get_library(
    library_id: int,
    _session: SessionDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[LibraryOut]:
    library = service.get(library_id)
    return ApiResponse(data=_library_out(service, library))


@router.patch("/libraries/{library_id}", response_model=ApiResponse[LibraryOut])
def update_library(
    library_id: int,
    payload: LibraryUpdate,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[LibraryOut]:
    library = service.update(
        library_id,
        **cast(Any, _library_payload(payload)),
    )
    return ApiResponse(data=_library_out(service, library))


@router.delete("/libraries/{library_id}", response_model=ApiResponse[dict[str, bool]])
def delete_library(
    library_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[dict[str, bool]]:
    service.delete(library_id)
    return ApiResponse(data={"ok": True})


@router.post(
    "/libraries/{library_id}/templates/preview",
    response_model=ApiResponse[TemplatePreviewOut],
)
def preview_template(
    library_id: int,
    payload: TemplatePreviewRequest,
    _session: SessionDep,
    service: Annotated[
        LibraryPreviewService, Depends(get_library_preview_service)
    ],
) -> ApiResponse[TemplatePreviewOut]:
    result = service.preview_template(
        library_id,
        mode=payload.mode,
        media_type=payload.media_type,
        template=payload.template,
        context=payload.context.model_dump(),
    )
    return ApiResponse(
        data=TemplatePreviewOut(
            rendered=result.rendered,
            valid=result.valid,
            error=result.error,
            warnings=list(result.warnings),
        )
    )


@router.post(
    "/libraries/{library_id}/exclusions/preview",
    response_model=ApiResponse[ExclusionsPreviewOut],
)
def preview_exclusions(
    library_id: int,
    payload: ExclusionsPreviewRequest,
    _session: SessionDep,
    service: Annotated[
        LibraryPreviewService, Depends(get_library_preview_service)
    ],
) -> ApiResponse[ExclusionsPreviewOut]:
    result = service.preview_exclusions(
        library_id,
        exclusions=payload.exclusions,
        limit=payload.limit,
    )
    return ApiResponse(
        data=ExclusionsPreviewOut(
            scanned=result.scanned,
            allowed=result.allowed,
            excluded=result.excluded,
            truncated=result.truncated,
            samples=[
                ExclusionSampleOut(
                    path=sample.path,
                    relative_path=sample.relative_path,
                    allowed=sample.allowed,
                    reason=sample.reason,
                )
                for sample in result.samples
            ],
        )
    )
