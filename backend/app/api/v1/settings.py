from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CsrfDep, SessionDep, get_settings_service
from app.api.envelope import ApiResponse
from app.api.schemas.settings import SettingsOut, SettingsUpdate
from app.application.settings_service import SettingsService

router = APIRouter(prefix="/api/v1", tags=["settings"])


@router.get("/settings", response_model=ApiResponse[SettingsOut])
def get_settings(
    _session: SessionDep,
    service: Annotated[SettingsService, Depends(get_settings_service)],
) -> ApiResponse[SettingsOut]:
    return ApiResponse(data=SettingsOut.from_effective(service.effective()))


@router.patch("/settings", response_model=ApiResponse[SettingsOut])
def update_settings(
    payload: SettingsUpdate,
    _session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[SettingsService, Depends(get_settings_service)],
) -> ApiResponse[SettingsOut]:
    effective = service.update(**payload.model_dump(exclude_unset=True))
    return ApiResponse(data=SettingsOut.from_effective(effective))
