from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError

from app.adapters.db.engine import Database
from app.domain.models.library import Library
from app.domain.values.media_type import MediaType
from app.domain.values.paths import path_key
from app.errors import Conflict

_SELECT = (
    "SELECT id, name, endpoint_id, root_path, media_type, default_provider, "
    "provider_fallback_json, language, exclusions_json, templates_json, "
    "execution_concurrency, write_options_json, strm_json, "
    "scan_schedule, auto_execute, writable, last_scan_at_ms, "
    "created_at_ms, updated_at_ms FROM libraries"
)


def _to_library(row: RowMapping) -> Library:
    return Library(
        id=int(row["id"]),
        name=str(row["name"]),
        endpoint_id=int(row["endpoint_id"]),
        root_path=str(row["root_path"]),
        media_type=MediaType(str(row["media_type"])),
        default_provider=(
            str(row["default_provider"]) if row["default_provider"] is not None else None
        ),
        provider_fallback=list(json.loads(row["provider_fallback_json"])),
        language=str(row["language"]),
        exclusions=dict(json.loads(row["exclusions_json"])),
        templates=dict(json.loads(row["templates_json"])),
        execution_concurrency=int(row["execution_concurrency"]),
        write_options=dict(json.loads(row["write_options_json"])),
        strm=dict(json.loads(row["strm_json"])),
        scan_schedule=str(row["scan_schedule"]) if row["scan_schedule"] is not None else None,
        auto_execute=bool(row["auto_execute"]),
        writable=bool(row["writable"]),
        last_scan_at_ms=(
            int(row["last_scan_at_ms"]) if row["last_scan_at_ms"] is not None else None
        ),
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
    )


class LibraryRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def list_all(self) -> list[Library]:
        with self._db.read() as connection:
            rows = connection.execute(text(f"{_SELECT} ORDER BY id")).mappings().all()
        return [_to_library(row) for row in rows]

    def list_by_endpoint(self, endpoint_id: int) -> list[Library]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(f"{_SELECT} WHERE endpoint_id = :endpoint_id ORDER BY id"),
                    {"endpoint_id": endpoint_id},
                )
                .mappings()
                .all()
            )
        return [_to_library(row) for row in rows]

    def get(self, library_id: int) -> Library | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(f"{_SELECT} WHERE id = :library_id"),
                    {"library_id": library_id},
                )
                .mappings()
                .first()
            )
        return _to_library(row) if row is not None else None

    def create(
        self,
        *,
        name: str,
        endpoint_id: int,
        root_path: str,
        media_type: MediaType,
        default_provider: str | None,
        provider_fallback: list[str],
        language: str,
        exclusions: dict[str, object],
        templates: dict[str, object],
        auto_execute: bool,
        writable: bool,
        now_ms: int,
        execution_concurrency: int = 4,
        write_options: dict[str, object] | None = None,
        strm: dict[str, object] | None = None,
    ) -> Library:
        try:
            with self._db.write() as connection:
                row = (
                    connection.execute(
                        text(
                            "INSERT INTO libraries "
                            "(name, endpoint_id, root_path, root_path_key, media_type, "
                            "default_provider, provider_fallback_json, language, "
                            "exclusions_json, templates_json, execution_concurrency, "
                            "write_options_json, strm_json, auto_execute, writable, "
                            "created_at_ms, updated_at_ms) "
                            "VALUES (:name, :endpoint_id, :root_path, :root_path_key, "
                            ":media_type, :default_provider, :provider_fallback_json, "
                            ":language, :exclusions_json, :templates_json, "
                            ":execution_concurrency, COALESCE(:write_options_json, '{}'), "
                            "COALESCE(:strm_json, '{}'), "
                            ":auto_execute, :writable, :now_ms, :now_ms) "
                            "RETURNING id, name, endpoint_id, root_path, media_type, "
                            "default_provider, provider_fallback_json, language, "
                            "exclusions_json, templates_json, execution_concurrency, "
                            "write_options_json, strm_json, scan_schedule, "
                            "auto_execute, writable, last_scan_at_ms, "
                            "created_at_ms, updated_at_ms"
                        ),
                        {
                            "name": name,
                            "endpoint_id": endpoint_id,
                            "root_path": root_path,
                            "root_path_key": path_key(root_path),
                            "media_type": str(media_type),
                            "default_provider": default_provider,
                            "provider_fallback_json": json.dumps(
                                provider_fallback, ensure_ascii=False
                            ),
                            "language": language,
                            "exclusions_json": json.dumps(exclusions, ensure_ascii=False),
                            "templates_json": json.dumps(templates, ensure_ascii=False),
                            "execution_concurrency": execution_concurrency,
                            "write_options_json": (
                                json.dumps(write_options, ensure_ascii=False)
                                if write_options is not None
                                else None
                            ),
                            "strm_json": (
                                json.dumps(strm, ensure_ascii=False)
                                if strm is not None
                                else None
                            ),
                            "auto_execute": int(auto_execute),
                            "writable": int(writable),
                            "now_ms": now_ms,
                        },
                    )
                    .mappings()
                    .one()
                )
        except IntegrityError as exc:
            raise Conflict("该端点下已存在相同根路径的媒体库") from exc
        return _to_library(row)

    def update(
        self,
        library_id: int,
        *,
        name: str,
        root_path: str,
        media_type: MediaType,
        default_provider: str | None,
        provider_fallback: list[str],
        language: str,
        exclusions: dict[str, object],
        templates: dict[str, object],
        auto_execute: bool,
        writable: bool,
        now_ms: int,
        execution_concurrency: int | None = None,
        write_options: dict[str, object] | None = None,
        strm: dict[str, object] | None = None,
    ) -> Library:
        try:
            with self._db.write() as connection:
                row = (
                    connection.execute(
                        text(
                            "UPDATE libraries SET "
                            "name = :name, root_path = :root_path, "
                            "root_path_key = :root_path_key, media_type = :media_type, "
                            "default_provider = :default_provider, "
                            "provider_fallback_json = :provider_fallback_json, "
                            "language = :language, exclusions_json = :exclusions_json, "
                            "templates_json = :templates_json, "
                            "execution_concurrency = COALESCE(:execution_concurrency, "
                            "execution_concurrency), "
                            "write_options_json = COALESCE(:write_options_json, "
                            "write_options_json), "
                            "strm_json = COALESCE(:strm_json, strm_json), "
                            "auto_execute = :auto_execute, writable = :writable, "
                            "updated_at_ms = :now_ms, row_version = row_version + 1 "
                            "WHERE id = :library_id "
                            "RETURNING id, name, endpoint_id, root_path, media_type, "
                            "default_provider, provider_fallback_json, language, "
                            "exclusions_json, templates_json, execution_concurrency, "
                            "write_options_json, strm_json, scan_schedule, "
                            "auto_execute, writable, last_scan_at_ms, "
                            "created_at_ms, updated_at_ms"
                        ),
                        {
                            "library_id": library_id,
                            "name": name,
                            "root_path": root_path,
                            "root_path_key": path_key(root_path),
                            "media_type": str(media_type),
                            "default_provider": default_provider,
                            "provider_fallback_json": json.dumps(
                                provider_fallback, ensure_ascii=False
                            ),
                            "language": language,
                            "exclusions_json": json.dumps(exclusions, ensure_ascii=False),
                            "templates_json": json.dumps(templates, ensure_ascii=False),
                            "execution_concurrency": execution_concurrency,
                            "write_options_json": (
                                json.dumps(write_options, ensure_ascii=False)
                                if write_options is not None
                                else None
                            ),
                            "strm_json": (
                                json.dumps(strm, ensure_ascii=False)
                                if strm is not None
                                else None
                            ),
                            "auto_execute": int(auto_execute),
                            "writable": int(writable),
                            "now_ms": now_ms,
                        },
                    )
                    .mappings()
                    .one()
                )
        except IntegrityError as exc:
            raise Conflict("该端点下已存在相同根路径的媒体库") from exc
        return _to_library(row)

    def update_strm(
        self, library_id: int, strm: dict[str, object], now_ms: int
    ) -> Library:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "UPDATE libraries SET strm_json = :strm_json, "
                        "updated_at_ms = :now_ms, row_version = row_version + 1 "
                        "WHERE id = :library_id "
                        "RETURNING id, name, endpoint_id, root_path, media_type, "
                        "default_provider, provider_fallback_json, language, "
                        "exclusions_json, templates_json, execution_concurrency, "
                        "write_options_json, strm_json, scan_schedule, "
                        "auto_execute, writable, last_scan_at_ms, "
                        "created_at_ms, updated_at_ms"
                    ),
                    {
                        "library_id": library_id,
                        "strm_json": json.dumps(strm, ensure_ascii=False),
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .one()
            )
        return _to_library(row)

    def update_last_scan(self, library_id: int, now_ms: int) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE libraries SET last_scan_at_ms = :now_ms, "
                    "updated_at_ms = :now_ms, row_version = row_version + 1 "
                    "WHERE id = :library_id"
                ),
                {"library_id": library_id, "now_ms": now_ms},
            )

    def set_writable_by_endpoint(
        self, endpoint_id: int, writable: bool, now_ms: int
    ) -> int:
        with self._db.write() as connection:
            result = connection.execute(
                text(
                    "UPDATE libraries SET writable = :writable, "
                    "updated_at_ms = :now_ms, row_version = row_version + 1 "
                    "WHERE endpoint_id = :endpoint_id"
                ),
                {
                    "endpoint_id": endpoint_id,
                    "writable": int(writable),
                    "now_ms": now_ms,
                },
            )
        return int(result.rowcount or 0)

    def delete(self, library_id: int) -> None:
        try:
            with self._db.write() as connection:
                connection.execute(
                    text("DELETE FROM libraries WHERE id = :library_id"),
                    {"library_id": library_id},
                )
        except IntegrityError as exc:
            raise Conflict("媒体库仍包含剧集或媒体文件，不能删除") from exc
