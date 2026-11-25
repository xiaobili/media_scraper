"""Application factory."""

from fastapi import FastAPI

from app import __version__


def create_app() -> FastAPI:
    app = FastAPI(
        title="Media Scraper API",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/openapi.json",
    )

    @app.get("/healthz", tags=["system"])
    def healthz() -> dict[str, str]:
        return {"status": "ok", "database": "ok"}

    return app
