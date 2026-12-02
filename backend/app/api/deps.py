from __future__ import annotations

import secrets
from typing import Annotated, cast

from fastapi import Depends, Request

from app.adapters.db.repositories.provider_cache import ProviderCacheRepository
from app.adapters.db.repositories.task_logs import TaskLogRepository
from app.adapters.events import EventBroker
from app.application.auth_service import AuthService, AuthSession
from app.application.execute_service import ExecuteService
from app.application.filesystem_service import FilesystemService
from app.application.library_preview_service import LibraryPreviewService
from app.application.library_service import LibraryService
from app.application.match_service import MatchService
from app.application.plan_service import PlanService
from app.application.scrape_service import ScrapeService
from app.application.series_query_service import SeriesQueryService
from app.application.settings_service import SettingsService
from app.application.source_service import SourceService
from app.application.task_service import TaskService
from app.application.undo_service import UndoService
from app.config import Settings
from app.domain.models.session import SessionRecord
from app.domain.models.user import User
from app.errors import AuthenticationError, PermissionDenied


def get_auth_service(request: Request) -> AuthService:
    return cast(AuthService, request.app.state.auth_service)


def get_source_service(request: Request) -> SourceService:
    return cast(SourceService, request.app.state.source_service)


def get_library_service(request: Request) -> LibraryService:
    return cast(LibraryService, request.app.state.library_service)


def get_filesystem_service(request: Request) -> FilesystemService:
    return cast(FilesystemService, request.app.state.filesystem_service)


def get_library_preview_service(request: Request) -> LibraryPreviewService:
    return cast(
        LibraryPreviewService, request.app.state.library_preview_service
    )


def get_settings_service(request: Request) -> SettingsService:
    return cast(SettingsService, request.app.state.settings_service)


def get_match_service(request: Request) -> MatchService:
    return cast(MatchService, request.app.state.match_service)


def get_scrape_service(request: Request) -> ScrapeService:
    return cast(ScrapeService, request.app.state.scrape_service)


def get_series_query_service(request: Request) -> SeriesQueryService:
    return cast(SeriesQueryService, request.app.state.series_query_service)


def get_plan_service(request: Request) -> PlanService:
    return cast(PlanService, request.app.state.plan_service)


def get_execute_service(request: Request) -> ExecuteService:
    return cast(ExecuteService, request.app.state.execute_service)


def get_undo_service(request: Request) -> UndoService:
    return cast(UndoService, request.app.state.undo_service)


def get_task_service(request: Request) -> TaskService:
    return cast(TaskService, request.app.state.task_service)


def get_event_broker(request: Request) -> EventBroker:
    return cast(EventBroker, request.app.state.event_broker)


def get_provider_cache(request: Request) -> ProviderCacheRepository:
    return cast(ProviderCacheRepository, request.app.state.provider_cache)


def get_task_logs(request: Request) -> TaskLogRepository:
    return cast(TaskLogRepository, request.app.state.task_log_repository)


def get_session(
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthSession:
    settings = cast(Settings, request.app.state.settings)
    if settings.auth_disabled:
        disabled_user = User(id=0, username="admin", created_at_ms=0)
        disabled_session = SessionRecord(
            id="disabled", user_id=0, csrf_token="", expires_at_ms=0
        )
        return AuthSession(user=disabled_user, session=disabled_session, disabled=True)

    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise AuthenticationError()
    return service.authenticate(token)


def require_csrf(
    request: Request,
    session: Annotated[AuthSession, Depends(get_session)],
) -> None:
    if session.disabled:
        return
    provided = request.headers.get("X-CSRF-Token", "")
    if not provided or not secrets.compare_digest(provided, session.session.csrf_token):
        raise PermissionDenied("CSRF 校验失败")


SessionDep = Annotated[AuthSession, Depends(get_session)]
CsrfDep = Annotated[None, Depends(require_csrf)]
