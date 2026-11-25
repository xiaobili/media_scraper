from __future__ import annotations

import secrets
from typing import Annotated, cast

from fastapi import Depends, Request

from app.application.auth_service import AuthService, AuthSession
from app.application.library_service import LibraryService
from app.application.source_service import SourceService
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
