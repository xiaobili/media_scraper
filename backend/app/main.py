"""Application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import __version__
from app.adapters.db.engine import Database
from app.adapters.db.repositories.sessions import SessionRepository
from app.adapters.db.repositories.users import UserRepository
from app.adapters.security import PasswordService
from app.api.exception_handlers import register_exception_handlers
from app.api.v1.auth import router as auth_router
from app.application.auth_service import AuthService, LoginRateLimiter
from app.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or Settings()
    resolved.ensure_data_dir()
    database = Database(resolved.resolved_database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database.initialize()
        app.state.database = database
        app.state.settings = resolved
        try:
            yield
        finally:
            database.close()

    app = FastAPI(
        title="Media Scraper API",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    users = UserRepository(database)
    sessions = SessionRepository(database)
    passwords = PasswordService(
        time_cost=resolved.argon2_time_cost,
        memory_cost=resolved.argon2_memory_cost,
        parallelism=resolved.argon2_parallelism,
    )
    limiter = LoginRateLimiter(
        max_attempts=resolved.login_max_attempts,
        window_seconds=resolved.login_window_seconds,
    )
    auth_service = AuthService(
        users=users,
        sessions=sessions,
        passwords=passwords,
        settings=resolved,
        limiter=limiter,
    )

    app.state.database = database
    app.state.settings = resolved
    app.state.auth_service = auth_service

    register_exception_handlers(app)
    app.include_router(auth_router)

    @app.get("/healthz", tags=["system"], response_model=None)
    def healthz(request: Request) -> JSONResponse:
        if not request.app.state.database.check():
            return JSONResponse(
                status_code=503,
                content={"status": "degraded", "database": "unavailable"},
            )
        return JSONResponse(status_code=200, content={"status": "ok", "database": "ok"})

    return app
