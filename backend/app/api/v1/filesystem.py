from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import SessionDep, get_filesystem_service
from app.api.envelope import ApiResponse
from app.api.schemas.filesystem import EntryOut
from app.application.filesystem_service import FilesystemService

router = APIRouter(prefix="/api/v1", tags=["filesystem"])


@router.get("/fs/entries", response_model=ApiResponse[list[EntryOut]])
def list_server_entries(
    _session: SessionDep,
    service: Annotated[FilesystemService, Depends(get_filesystem_service)],
    path: str | None = None,
    dirs_only: bool = True,
) -> ApiResponse[list[EntryOut]]:
    entries = service.browse(path, dirs_only=dirs_only)
    return ApiResponse(data=[EntryOut.from_entry(entry) for entry in entries])
