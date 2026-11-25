"""Application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import __version__
from app.adapters.db.engine import Database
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
    app.state.database = database
    app.state.settings = resolved

    @app.get("/healthz", tags=["system"], response_model=None)
    def healthz(request: Request) -> JSONResponse:
        if not request.app.state.database.check():
            return JSONResponse(
                status_code=503,
                content={"status": "degraded", "database": "unavailable"},
            )
        return JSONResponse(status_code=200, content={"status": "ok", "database": "ok"})

    return app
