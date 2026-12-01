from __future__ import annotations

from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends

from app.api.deps import (
    CsrfDep,
    SessionDep,
    get_library_preview_service,
    get_library_service,
    get_task_service,
)
from app.api.envelope import ApiResponse
from app.api.schemas.libraries import (
    ExclusionSampleOut,
    ExclusionsPreviewOut,
    ExclusionsPreviewRequest,
    LibraryCreate,
    LibraryOut,
    LibraryStrmConfigBody,
    LibraryStrmOut,
    LibraryStrmUpdate,
    LibraryUpdate,
    StrmPlanCreateRequest,
    TemplatePreviewOut,
    TemplatePreviewRequest,
)
from app.api.schemas.tasks import TaskOut
from app.application.library_preview_service import LibraryPreviewService
from app.application.library_service import LibraryService
from app.application.task_service import TaskService
from app.domain.models.library import Library
from app.domain.values.strm import (
    StrmMirrorConfig,
    resolve_strm_write_options,
    strm_write_options_payload,
)
from app.errors import ValidationError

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


def _strm_out(
    service: LibraryService, library_id: int
) -> LibraryStrmOut | None:
    resolved = service.get_strm(library_id)
    if resolved is None:
        return None
    config, artifact_count = resolved
    return LibraryStrmOut(
        mode=cast(Any, config.mode),
        endpoint_id=config.endpoint_id,
        root_path=config.root_path,
        write_options=strm_write_options_payload(config.write_options),
        artifact_count=artifact_count,
        destination_writable=service.strm_destination_writable(config),
    )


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
        strm=_strm_out(service, library.id),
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
                strm=_strm_out(service, library.id),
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
    keep_old_artifacts: bool = False,
) -> ApiResponse[dict[str, bool]]:
    service.delete(library_id, keep_old_artifacts=keep_old_artifacts)
    return ApiResponse(data={"ok": True})


@router.get(
    "/libraries/{library_id}/strm",
    response_model=ApiResponse[LibraryStrmOut | None],
)
def get_library_strm(
    library_id: int,
    _session: SessionDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[LibraryStrmOut | None]:
    return ApiResponse(data=_strm_out(service, library_id))


@router.put(
    "/libraries/{library_id}/strm",
    response_model=ApiResponse[LibraryOut],
)
def update_library_strm(
    library_id: int,
    payload: LibraryStrmUpdate,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
) -> ApiResponse[LibraryOut]:
    try:
        body: LibraryStrmConfigBody = payload.resolved()
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    config = StrmMirrorConfig(
        mode=body.mode,
        endpoint_id=body.endpoint_id,
        root_path=body.root_path,
        write_options=resolve_strm_write_options(
            body.write_options.model_dump(exclude_none=True)
        ),
    )
    library = service.update_strm(
        library_id, config, keep_old_artifacts=payload.keep_old_artifacts
    )
    return ApiResponse(data=_library_out(service, library))


@router.delete(
    "/libraries/{library_id}/strm",
    response_model=ApiResponse[LibraryOut],
)
def clear_library_strm(
    library_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[LibraryService, Depends(get_library_service)],
    keep_old_artifacts: bool = False,
) -> ApiResponse[LibraryOut]:
    library = service.clear_strm(
        library_id, keep_old_artifacts=keep_old_artifacts
    )
    return ApiResponse(data=_library_out(service, library))


@router.post(
    "/libraries/{library_id}/strm-plans",
    response_model=ApiResponse[TaskOut],
)
def create_strm_plan(
    library_id: int,
    payload: StrmPlanCreateRequest,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    task = service.enqueue_strm_plan(library_id, payload.series_ids)
    return ApiResponse(data=TaskOut.from_domain(task))


@router.post(
    "/libraries/{library_id}/strm/cleanup-plans",
    response_model=ApiResponse[TaskOut],
)
def create_strm_cleanup_plan(
    library_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    task = service.enqueue_strm_cleanup(library_id)
    return ApiResponse(data=TaskOut.from_domain(task))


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
