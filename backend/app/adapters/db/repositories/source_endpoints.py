from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError

from app.adapters.db.engine import Database
from app.domain.models.source import SourceEndpoint
from app.domain.values.capabilities import Capabilities
from app.errors import Conflict

_SELECT = (
    "SELECT id, name, type, base_path, base_url, auth_mode, username, "
    "capabilities_json, writable, last_checked_at_ms, last_error, "
    "created_at_ms, updated_at_ms, strm_base_url, strm_url_template "
    "FROM source_endpoints"
)


def _to_source(row: RowMapping) -> SourceEndpoint:
    return SourceEndpoint(
        id=int(row["id"]),
        name=str(row["name"]),
        type=str(row["type"]),
        base_path=str(row["base_path"]) if row["base_path"] is not None else None,
        base_url=str(row["base_url"]) if row["base_url"] is not None else None,
        auth_mode=str(row["auth_mode"]) if row["auth_mode"] is not None else None,
        username=str(row["username"]) if row["username"] is not None else None,
        capabilities=Capabilities.from_dict(json.loads(row["capabilities_json"])),
        writable=bool(row["writable"]),
        last_checked_at_ms=(
            int(row["last_checked_at_ms"]) if row["last_checked_at_ms"] is not None else None
        ),
        last_error=str(row["last_error"]) if row["last_error"] is not None else None,
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
        strm_base_url=(
            str(row["strm_base_url"]) if row["strm_base_url"] is not None else None
        ),
        strm_url_template=(
            str(row["strm_url_template"])
            if row["strm_url_template"] is not None
            else None
        ),
    )


class SourceEndpointRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def list_all(self) -> list[SourceEndpoint]:
        with self._db.read() as connection:
            rows = connection.execute(text(f"{_SELECT} ORDER BY id")).mappings().all()
        return [_to_source(row) for row in rows]

    def get(self, endpoint_id: int) -> SourceEndpoint | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(f"{_SELECT} WHERE id = :endpoint_id"),
                    {"endpoint_id": endpoint_id},
                )
                .mappings()
                .first()
            )
        return _to_source(row) if row is not None else None

    def get_credentials_blob(self, endpoint_id: int) -> bytes | None:
        with self._db.read() as connection:
            row = connection.execute(
                text("SELECT credentials_enc FROM source_endpoints WHERE id = :endpoint_id"),
                {"endpoint_id": endpoint_id},
            ).first()
        if row is None or row[0] is None:
            return None
        return bytes(row[0])

    def create(
        self,
        *,
        name: str,
        type: str,
        base_path: str | None,
        base_url: str | None,
        auth_mode: str | None,
        username: str | None,
        credentials_enc: bytes | None,
        capabilities: Capabilities,
        now_ms: int,
        strm_base_url: str | None = None,
        strm_url_template: str | None = None,
    ) -> SourceEndpoint:
        try:
            with self._db.write() as connection:
                row = (
                    connection.execute(
                        text(
                            "INSERT INTO source_endpoints "
                            "(name, type, base_path, base_url, auth_mode, username, "
                            "credentials_enc, capabilities_json, writable, "
                            "created_at_ms, updated_at_ms, strm_base_url, "
                            "strm_url_template) "
                            "VALUES (:name, :type, :base_path, :base_url, :auth_mode, "
                            ":username, :credentials_enc, :capabilities_json, 0, "
                            ":now_ms, :now_ms, :strm_base_url, :strm_url_template) "
                            "RETURNING id, name, type, base_path, base_url, auth_mode, "
                            "username, capabilities_json, writable, last_checked_at_ms, "
                            "last_error, created_at_ms, updated_at_ms, strm_base_url, "
                            "strm_url_template"
                        ),
                        {
                            "name": name,
                            "type": type,
                            "base_path": base_path,
                            "base_url": base_url,
                            "auth_mode": auth_mode,
                            "username": username,
                            "credentials_enc": credentials_enc,
                            "capabilities_json": json.dumps(
                                capabilities.to_dict(), ensure_ascii=False
                            ),
                            "now_ms": now_ms,
                            "strm_base_url": strm_base_url,
                            "strm_url_template": strm_url_template,
                        },
                    )
                    .mappings()
                    .one()
                )
        except IntegrityError as exc:
            raise Conflict("媒体源端点名称已存在") from exc
        return _to_source(row)

    def update_basic(
        self,
        endpoint_id: int,
        *,
        name: str,
        base_path: str | None,
        base_url: str | None,
        auth_mode: str | None,
        username: str | None,
        now_ms: int,
        strm_base_url: str | None = None,
        strm_url_template: str | None = None,
    ) -> SourceEndpoint:
        try:
            with self._db.write() as connection:
                row = (
                    connection.execute(
                        text(
                            "UPDATE source_endpoints SET "
                            "name = :name, base_path = :base_path, base_url = :base_url, "
                            "auth_mode = :auth_mode, username = :username, "
                            "strm_base_url = :strm_base_url, "
                            "strm_url_template = :strm_url_template, "
                            "updated_at_ms = :now_ms, row_version = row_version + 1 "
                            "WHERE id = :endpoint_id "
                            "RETURNING id, name, type, base_path, base_url, auth_mode, "
                            "username, capabilities_json, writable, last_checked_at_ms, "
                            "last_error, created_at_ms, updated_at_ms, strm_base_url, "
                            "strm_url_template"
                        ),
                        {
                            "endpoint_id": endpoint_id,
                            "name": name,
                            "base_path": base_path,
                            "base_url": base_url,
                            "auth_mode": auth_mode,
                            "username": username,
                            "now_ms": now_ms,
                            "strm_base_url": strm_base_url,
                            "strm_url_template": strm_url_template,
                        },
                    )
                    .mappings()
                    .one()
                )
        except IntegrityError as exc:
            raise Conflict("媒体源端点名称已存在") from exc
        return _to_source(row)

    def update_credentials(
        self, endpoint_id: int, credentials_enc: bytes, now_ms: int
    ) -> SourceEndpoint:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "UPDATE source_endpoints SET credentials_enc = :credentials_enc, "
                        "updated_at_ms = :now_ms, row_version = row_version + 1 "
                        "WHERE id = :endpoint_id "
                        "RETURNING id, name, type, base_path, base_url, auth_mode, "
                        "username, capabilities_json, writable, last_checked_at_ms, "
                        "last_error, created_at_ms, updated_at_ms, strm_base_url, strm_url_template"
                    ),
                    {
                        "endpoint_id": endpoint_id,
                        "credentials_enc": credentials_enc,
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .one()
            )
        return _to_source(row)

    def set_capabilities(
        self,
        endpoint_id: int,
        *,
        capabilities: Capabilities,
        writable: bool,
        last_error: str | None,
        now_ms: int,
    ) -> SourceEndpoint:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "UPDATE source_endpoints SET "
                        "capabilities_json = :capabilities_json, writable = :writable, "
                        "last_checked_at_ms = :now_ms, last_error = :last_error, "
                        "updated_at_ms = :now_ms, row_version = row_version + 1 "
                        "WHERE id = :endpoint_id "
                        "RETURNING id, name, type, base_path, base_url, auth_mode, "
                        "username, capabilities_json, writable, last_checked_at_ms, "
                        "last_error, created_at_ms, updated_at_ms, strm_base_url, strm_url_template"
                    ),
                    {
                        "endpoint_id": endpoint_id,
                        "capabilities_json": json.dumps(
                            capabilities.to_dict(), ensure_ascii=False
                        ),
                        "writable": int(writable),
                        "last_error": last_error,
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .one()
            )
        return _to_source(row)

    def delete(self, endpoint_id: int) -> None:
        try:
            with self._db.write() as connection:
                connection.execute(
                    text("DELETE FROM source_endpoints WHERE id = :endpoint_id"),
                    {"endpoint_id": endpoint_id},
                )
        except IntegrityError as exc:
            raise Conflict("媒体源端点仍被媒体库引用") from exc
