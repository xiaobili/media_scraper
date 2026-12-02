from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. All values can be overridden with MS_* env vars."""

    model_config = SettingsConfigDict(
        env_prefix="MS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = Field(default=Path("data"))
    static_dir: Path | None = None
    database_url: str | None = None
    app_secret: str | None = None
    auth_disabled: bool = False
    log_level: str = "INFO"
    task_workers: int = 4
    parse_workers: int | None = None
    session_cookie_name: str = "ms_session"
    session_ttl_seconds: int = 7 * 24 * 3600
    secure_cookies: bool = False
    argon2_time_cost: int = 3
    argon2_memory_cost: int = 65536
    argon2_parallelism: int = 4
    login_max_attempts: int = 5
    login_window_seconds: int = 300
    browse_roots: str = "/"

    tmdb_api_key: str | None = None
    tmdb_bearer_token: str | None = None
    tmdb_base_url: str = "https://api.themoviedb.org/3"
    tmdb_image_base_url: str = "https://image.tmdb.org/t/p/"
    tmdb_language: str = "zh-CN"
    tmdb_fallback_language: str = "en-US"
    bangumi_base_url: str = "https://api.bgm.tv/v0"
    bangumi_user_agent: str = "media-scraper/0.1 (self-hosted; contact: set-me)"
    bangumi_access_token: str | None = None
    http_proxy: str | None = None
    no_proxy: str | None = None
    provider_timeout_seconds: float = 20.0
    image_allowed_hosts: str = "image.tmdb.org,lain.bgm.tv"
    provider_search_ttl_seconds: int = 86_400
    provider_detail_ttl_seconds: int = 604_800
    provider_image_ttl_seconds: int = 2_592_000

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite+pysqlite:///{self.data_dir / 'media_scraper.db'}"

    @property
    def resolved_browse_roots(self) -> list[str]:
        roots = [part.strip() for part in self.browse_roots.split(",") if part.strip()]
        return roots or ["/"]

    @property
    def schema_path(self) -> Path:
        return Path(__file__).parent / "adapters" / "db" / "schema.sql"

    @property
    def secret_key_path(self) -> Path:
        return self.data_dir / "secret.key"

    def ensure_data_dir(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
