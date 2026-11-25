from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.adapters.db.repositories.provider_cache import ProviderCacheRepository
from app.api.deps import CsrfDep, SessionDep, get_provider_cache
from app.api.envelope import ApiResponse
from app.api.schemas.cache import CacheClearOut, CacheClearRequest

router = APIRouter(prefix="/api/v1", tags=["cache"])


@router.post("/cache/clear", response_model=ApiResponse[CacheClearOut])
def clear_cache(
    payload: CacheClearRequest,
    _session: SessionDep,
    _csrf: CsrfDep,
    cache: Annotated[ProviderCacheRepository, Depends(get_provider_cache)],
) -> ApiResponse[CacheClearOut]:
    return ApiResponse(data=CacheClearOut(cleared=cache.clear(payload.provider)))
