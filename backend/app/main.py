"""Application factory."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.adapters.db.encrypted_data import has_encrypted_credentials
from app.adapters.db.engine import Database
from app.adapters.db.repositories.episodes import EpisodeRepository
from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.library_stats import LibraryStatsRepository
from app.adapters.db.repositories.media_files import MediaFileRepository
from app.adapters.db.repositories.operations import OperationRepository
from app.adapters.db.repositories.plans import PlanRepository
from app.adapters.db.repositories.provider_cache import ProviderCacheRepository
from app.adapters.db.repositories.seasons import SeasonRepository
from app.adapters.db.repositories.series import SeriesRepository
from app.adapters.db.repositories.sessions import SessionRepository
from app.adapters.db.repositories.settings import SettingsRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.db.repositories.strm_artifacts import StrmArtifactRepository
from app.adapters.db.repositories.task_logs import TaskLogRepository
from app.adapters.db.repositories.tasks import TaskRepository
from app.adapters.db.repositories.users import UserRepository
from app.adapters.events import EventBroker
from app.adapters.images import HttpImageFetcher
from app.adapters.parsing.guessit_parser import GuessitParser
from app.adapters.secrets import SecretCipher
from app.adapters.security import PasswordService
from app.adapters.storage.factory import StorageFactory
from app.api.envelope import ErrorResponse
from app.api.exception_handlers import register_exception_handlers
from app.api.v1.auth import router as auth_router
from app.api.v1.cache import router as cache_router
from app.api.v1.events import router as events_router
from app.api.v1.filesystem import router as filesystem_router
from app.api.v1.libraries import router as libraries_router
from app.api.v1.plans import router as plans_router
from app.api.v1.series import router as series_router
from app.api.v1.settings import router as settings_router
from app.api.v1.sources import router as sources_router
from app.api.v1.tasks import router as tasks_router
from app.application.auth_service import AuthService, LoginRateLimiter
from app.application.execute_service import ExecuteService
from app.application.filesystem_service import FilesystemService
from app.application.library_preview_service import LibraryPreviewService
from app.application.library_service import LibraryService
from app.application.match_service import MatchService
from app.application.plan_service import PlanService
from app.application.provider_factory import ProviderFactory
from app.application.provider_registry import ProviderRegistry
from app.application.scan_service import ScanService
from app.application.scrape_service import ScrapeService
from app.application.series_query_service import SeriesQueryService
from app.application.settings_service import SettingsService
from app.application.source_service import SourceService
from app.application.strm_execute_service import StrmExecuteService
from app.application.strm_plan_service import StrmPlanService
from app.application.strm_undo_service import StrmUndoService
from app.application.task_service import TaskService
from app.application.undo_service import UndoService
from app.clock import now_ms
from app.config import Settings
from app.workers.runner import TaskRunner


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or Settings()
    resolved.ensure_data_dir()
    database = Database(resolved.resolved_database_url)
    image_client = httpx.Client(timeout=resolved.provider_timeout_seconds)
    storage_client = httpx.Client(
        timeout=httpx.Timeout(300.0, connect=10.0)
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database.initialize()
        if cipher.generated:
            if has_encrypted_credentials(database):
                raise RuntimeError(
                    f"密钥文件 {resolved.secret_key_path} 不存在，但数据库中存在加密凭据。"
                    "请恢复原 secret.key 或设置 MS_APP_SECRET；"
                    "为避免凭据永久失效，未生成新密钥。"
                )
            cipher.persist_key(resolved.secret_key_path)
        settings_service.reload()
        plan_repository.recover_executing(now_ms())
        app.state.database = database
        app.state.settings = resolved
        task_runner.start(asyncio.get_running_loop())
        try:
            yield
        finally:
            task_runner.stop()
            database.close()
            image_client.close()
            storage_client.close()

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

    cipher = SecretCipher.from_secret_or_file(
        resolved.app_secret, resolved.secret_key_path
    )
    source_repository = SourceEndpointRepository(database)
    library_repository = LibraryRepository(database)
    library_stats_repository = LibraryStatsRepository(database)
    strm_artifact_repository = StrmArtifactRepository(database)
    media_file_repository = MediaFileRepository(database)
    series_repository = SeriesRepository(database)
    season_repository = SeasonRepository(database)
    episode_repository = EpisodeRepository(database)
    storage_factory = StorageFactory(
        source_repository, cipher, client=storage_client
    )
    source_service = SourceService(
        source_repository, library_repository, cipher, storage_factory
    )
    filesystem_service = FilesystemService(resolved.resolved_browse_roots)
    library_service = LibraryService(
        source_repository,
        library_repository,
        library_stats_repository,
        strm_artifact_repository,
    )
    library_preview_service = LibraryPreviewService(
        library_repository, source_repository, storage_factory
    )
    scan_service = ScanService(
        database=database,
        sources=source_repository,
        libraries=library_repository,
        media_files=media_file_repository,
        series=series_repository,
        parser=GuessitParser(),
        storage_factory=storage_factory,
    )

    provider_cache = ProviderCacheRepository(database)
    provider_registry = ProviderRegistry()
    settings_repository = SettingsRepository(database, cipher)
    provider_factory = ProviderFactory(
        cache=provider_cache,
        timeout_seconds=resolved.provider_timeout_seconds,
        search_ttl_seconds=resolved.provider_search_ttl_seconds,
        detail_ttl_seconds=resolved.provider_detail_ttl_seconds,
        image_ttl_seconds=resolved.provider_image_ttl_seconds,
    )
    settings_service = SettingsService(
        repository=settings_repository,
        defaults=resolved,
        factory=provider_factory,
        registry=provider_registry,
    )
    for provider in provider_factory.build(settings_service.effective()):
        provider_registry.register(provider)
    match_service = MatchService(
        source_repository,
        library_repository,
        series_repository,
        provider_registry,
    )
    scrape_service = ScrapeService(
        series_repository,
        library_repository,
        provider_registry,
    )
    series_query_service = SeriesQueryService(
        series_repository,
        library_repository,
        season_repository,
        episode_repository,
        media_file_repository,
    )
    plan_repository = PlanRepository(database)
    operation_repository = OperationRepository(database)
    image_fetcher = HttpImageFetcher(
        image_client,
        resolved.data_dir / "tmp",
        allowed_hosts={
            host.strip()
            for host in resolved.image_allowed_hosts.split(",")
            if host.strip()
        },
    )
    plan_service = PlanService(
        library_repository,
        media_file_repository,
        series_repository,
        season_repository,
        episode_repository,
        plan_repository,
    )
    strm_plan_service = StrmPlanService(
        library_repository,
        media_file_repository,
        series_repository,
        season_repository,
        episode_repository,
        plan_repository,
        strm_artifact_repository,
        source_repository,
        storage_factory,
    )
    execute_service = ExecuteService(
        plan_repository,
        operation_repository,
        media_file_repository,
        series_repository,
        season_repository,
        episode_repository,
        source_repository,
        library_repository,
        storage_factory,
        image_fetcher=image_fetcher,
    )
    strm_execute_service = StrmExecuteService(
        plan_repository,
        operation_repository,
        library_repository,
        source_repository,
        strm_artifact_repository,
        storage_factory,
        image_fetcher=image_fetcher,
    )
    undo_service = UndoService(
        plan_repository,
        operation_repository,
        source_repository,
        library_repository,
        storage_factory,
    )
    strm_undo_service = StrmUndoService(
        plan_repository,
        operation_repository,
        source_repository,
        library_repository,
        strm_artifact_repository,
        storage_factory,
        image_fetcher=image_fetcher,
    )
    task_repository = TaskRepository(database)
    task_log_repository = TaskLogRepository(database)
    event_broker = EventBroker()
    task_service = TaskService(
        task_repository,
        library_repository,
        series_repository,
        plan_repository,
        source_repository,
    )
    task_runner = TaskRunner(
        task_repository,
        plan_repository,
        scan_service,
        match_service,
        scrape_service,
        plan_service,
        strm_plan_service,
        execute_service,
        strm_execute_service,
        undo_service,
        strm_undo_service,
        event_broker,
        task_log_repository,
    )

    app.state.database = database
    app.state.settings = resolved
    app.state.auth_service = auth_service
    app.state.source_service = source_service
    app.state.filesystem_service = filesystem_service
    app.state.library_service = library_service
    app.state.library_preview_service = library_preview_service
    app.state.library_stats_repository = library_stats_repository
    app.state.strm_artifact_repository = strm_artifact_repository
    app.state.media_file_repository = media_file_repository
    app.state.series_repository = series_repository
    app.state.season_repository = season_repository
    app.state.episode_repository = episode_repository
    app.state.scan_service = scan_service
    app.state.storage_factory = storage_factory
    app.state.provider_registry = provider_registry
    app.state.provider_cache = provider_cache
    app.state.settings_repository = settings_repository
    app.state.provider_factory = provider_factory
    app.state.settings_service = settings_service
    app.state.match_service = match_service
    app.state.scrape_service = scrape_service
    app.state.series_query_service = series_query_service
    app.state.plan_repository = plan_repository
    app.state.operation_repository = operation_repository
    app.state.plan_service = plan_service
    app.state.strm_plan_service = strm_plan_service
    app.state.execute_service = execute_service
    app.state.strm_execute_service = strm_execute_service
    app.state.undo_service = undo_service
    app.state.strm_undo_service = strm_undo_service
    app.state.image_fetcher = image_fetcher
    app.state.task_repository = task_repository
    app.state.task_log_repository = task_log_repository
    app.state.task_service = task_service
    app.state.task_runner = task_runner
    app.state.event_broker = event_broker
    app.state.cipher = cipher

    register_exception_handlers(app)
    app.include_router(auth_router)
    app.include_router(sources_router)
    app.include_router(filesystem_router)
    app.include_router(libraries_router)
    app.include_router(series_router)
    app.include_router(plans_router)
    app.include_router(tasks_router)
    app.include_router(events_router)
    app.include_router(cache_router)
    app.include_router(settings_router)

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
        components = schema.setdefault("components", {}).setdefault("schemas", {})
        components["ErrorResponse"] = ErrorResponse.model_json_schema()
        error_schema = {"$ref": "#/components/schemas/ErrorResponse"}
        for path, operations in schema.get("paths", {}).items():
            if not path.startswith("/api/v1") or path == "/api/v1/events":
                continue
            for operation in operations.values():
                if not isinstance(operation, dict):
                    continue
                responses = operation.setdefault("responses", {})
                for code in (
                    "400",
                    "401",
                    "403",
                    "404",
                    "409",
                    "422",
                    "429",
                    "500",
                    "502",
                ):
                    responses.setdefault(
                        code,
                        {
                            "description": "错误响应",
                            "content": {"application/json": {"schema": error_schema}},
                        },
                    )
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]

    @app.get("/healthz", tags=["system"], response_model=None)
    def healthz(request: Request) -> JSONResponse:
        if not request.app.state.database.check():
            return JSONResponse(
                status_code=503,
                content={"status": "degraded", "database": "unavailable"},
            )
        return JSONResponse(status_code=200, content={"status": "ok", "database": "ok"})

    static_dir = resolved.static_dir
    if static_dir is None:
        static_dir = Path(__file__).resolve().parent.parent / "static"
    static_dir = static_dir.resolve()
    if (static_dir / "index.html").is_file():
        assets_dir = static_dir / "assets"
        if assets_dir.is_dir():
            app.mount(
                "/assets",
                StaticFiles(directory=assets_dir),
                name="assets",
            )

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str) -> FileResponse:
            if full_path.startswith(("api/", "healthz", "openapi.json")):
                raise HTTPException(status_code=404)
            candidate = (static_dir / full_path).resolve()
            try:
                candidate.relative_to(static_dir)
            except ValueError as exc:
                raise HTTPException(status_code=404) from exc
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(static_dir / "index.html")

    return app
