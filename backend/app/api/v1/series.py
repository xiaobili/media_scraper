from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import (
    CsrfDep,
    SessionDep,
    get_match_service,
    get_series_query_service,
    get_task_service,
)
from app.api.envelope import ApiResponse, PagedData
from app.api.schemas.enums import ProviderKey, SeriesState
from app.api.schemas.series import (
    CandidateOut,
    MatchRequest,
    MediaFileOut,
    ScrapeRequest,
    SeasonOut,
    SeriesOut,
)
from app.api.schemas.tasks import TaskOut
from app.application.match_service import MatchService
from app.application.series_query_service import SeriesQueryService
from app.application.task_service import TaskService
from app.domain.models.episode import Episode

router = APIRouter(prefix="/api/v1", tags=["series"])


@router.get(
    "/libraries/{library_id}/series",
    response_model=ApiResponse[PagedData[SeriesOut]],
)
def list_series(
    library_id: int,
    _session: SessionDep,
    service: Annotated[SeriesQueryService, Depends(get_series_query_service)],
    state: SeriesState | None = None,
    q: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> ApiResponse[PagedData[SeriesOut]]:
    series, total = service.list_page(
        library_id,
        state=state,
        query=q,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        data=PagedData(
            items=[SeriesOut.from_domain(item) for item in series],
            total=total,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/series/{series_id}", response_model=ApiResponse[SeriesOut])
def get_series(
    series_id: int,
    _session: SessionDep,
    service: Annotated[SeriesQueryService, Depends(get_series_query_service)],
) -> ApiResponse[SeriesOut]:
    series, seasons, episodes = service.get_detail(series_id)
    by_season: dict[int, list[Episode]] = {}
    for episode in episodes:
        by_season.setdefault(episode.season_id, []).append(episode)
    season_out = [
        SeasonOut.from_domain(season, by_season.get(season.id, []))
        for season in seasons
    ]
    return ApiResponse(data=SeriesOut.from_domain(series, season_out))


@router.get(
    "/series/{series_id}/files",
    response_model=ApiResponse[list[MediaFileOut]],
)
def list_series_files(
    series_id: int,
    _session: SessionDep,
    service: Annotated[SeriesQueryService, Depends(get_series_query_service)],
) -> ApiResponse[list[MediaFileOut]]:
    return ApiResponse(
        data=[
            MediaFileOut.from_domain(media_file)
            for media_file in service.list_files(series_id)
        ]
    )


@router.get(
    "/series/{series_id}/candidates",
    response_model=ApiResponse[list[CandidateOut]],
)
def list_candidates(
    series_id: int,
    _session: SessionDep,
    service: Annotated[MatchService, Depends(get_match_service)],
    query: str | None = None,
    provider: ProviderKey | None = None,
) -> ApiResponse[list[CandidateOut]]:
    scored = service.search_candidates(
        series_id,
        query=query,
        provider_key=provider,
    )
    return ApiResponse(data=[CandidateOut.from_scored(item) for item in scored])


@router.patch("/series/{series_id}/match", response_model=ApiResponse[SeriesOut])
def match_series(
    series_id: int,
    payload: MatchRequest,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[MatchService, Depends(get_match_service)],
) -> ApiResponse[SeriesOut]:
    series = service.lock_match(
        series_id,
        provider_key=payload.provider,
        subject_id=payload.subject_id,
        lock=payload.lock,
    )
    return ApiResponse(data=SeriesOut.from_domain(series))


@router.delete("/series/{series_id}/match", response_model=ApiResponse[SeriesOut])
def clear_series_match(
    series_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[MatchService, Depends(get_match_service)],
) -> ApiResponse[SeriesOut]:
    series = service.clear_match(series_id)
    return ApiResponse(data=SeriesOut.from_domain(series))


@router.post("/series/{series_id}/ignore", response_model=ApiResponse[SeriesOut])
def ignore_series(
    series_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[MatchService, Depends(get_match_service)],
) -> ApiResponse[SeriesOut]:
    series = service.ignore_series(series_id)
    return ApiResponse(data=SeriesOut.from_domain(series))


@router.delete("/series/{series_id}/ignore", response_model=ApiResponse[SeriesOut])
def unignore_series(
    series_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[MatchService, Depends(get_match_service)],
) -> ApiResponse[SeriesOut]:
    series = service.unignore_series(series_id)
    return ApiResponse(data=SeriesOut.from_domain(series))


@router.post(
    "/libraries/{library_id}/match",
    response_model=ApiResponse[TaskOut],
)
def match_library(
    library_id: int,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    return ApiResponse(data=TaskOut.from_domain(service.enqueue_match(library_id)))


@router.post(
    "/series/{series_id}/scrape",
    response_model=ApiResponse[TaskOut],
)
def scrape_series(
    series_id: int,
    payload: ScrapeRequest,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> ApiResponse[TaskOut]:
    task = service.enqueue_scrape(series_id, payload.language)
    return ApiResponse(data=TaskOut.from_domain(task))
