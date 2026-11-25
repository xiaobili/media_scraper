from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request, Response

from app import __version__
from app.api.deps import CsrfDep, SessionDep, get_auth_service
from app.api.envelope import ApiResponse
from app.api.schemas.auth import (
    AuthData,
    AuthStatusOut,
    ChangePasswordRequest,
    LoginRequest,
    SetupRequest,
    UserOut,
)
from app.application.auth_service import AuthService, AuthSession
from app.config import Settings

router = APIRouter(prefix="/api/v1", tags=["auth"])


def _set_session_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
        path="/",
    )


def _auth_data(session: AuthSession, settings: Settings) -> AuthData:
    return AuthData(
        user=UserOut.from_user(session.user),
        csrf_token=session.session.csrf_token,
        auth_disabled=settings.auth_disabled,
    )


@router.get("/auth/status", response_model=ApiResponse[AuthStatusOut])
def auth_status(
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> ApiResponse[AuthStatusOut]:
    settings = cast(Settings, request.app.state.settings)
    return ApiResponse(
        data=AuthStatusOut(
            setup_required=service.setup_required(),
            auth_disabled=settings.auth_disabled,
            version=__version__,
        )
    )


@router.post("/setup", response_model=ApiResponse[AuthData])
def setup(
    payload: SetupRequest,
    request: Request,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> ApiResponse[AuthData]:
    session = service.setup(payload.username, payload.password)
    settings = cast(Settings, request.app.state.settings)
    _set_session_cookie(response, settings, session.session.id)
    return ApiResponse(data=_auth_data(session, settings))


@router.post("/auth/login", response_model=ApiResponse[AuthData])
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> ApiResponse[AuthData]:
    client_ip = request.client.host if request.client else "unknown"
    session = service.login(payload.username, payload.password, client_ip)
    settings = cast(Settings, request.app.state.settings)
    _set_session_cookie(response, settings, session.session.id)
    return ApiResponse(data=_auth_data(session, settings))


@router.get("/auth/me", response_model=ApiResponse[AuthData])
def me(
    request: Request,
    session: SessionDep,
) -> ApiResponse[AuthData]:
    settings = cast(Settings, request.app.state.settings)
    return ApiResponse(data=_auth_data(session, settings))


@router.post("/auth/password", response_model=ApiResponse[dict[str, bool]])
def change_password(
    payload: ChangePasswordRequest,
    session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> ApiResponse[dict[str, bool]]:
    service.change_password(
        session,
        payload.current_password,
        payload.new_password,
    )
    return ApiResponse(data={"ok": True})


@router.post("/auth/logout", response_model=ApiResponse[dict[str, bool]])
def logout(
    request: Request,
    response: Response,
    session: SessionDep,
    _csrf: CsrfDep,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> ApiResponse[dict[str, bool]]:
    if not session.disabled:
        service.logout(session.session.id)
    settings = cast(Settings, request.app.state.settings)
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    return ApiResponse(data={"ok": True})
