from __future__ import annotations

from sqlalchemy import bindparam, text
from sqlalchemy.engine import RowMapping

from app.adapters.db.engine import Database
from app.domain.models.strm_artifact import StrmArtifact
from app.domain.values.paths import path_key

_SELECT = (
    "SELECT id, library_id, endpoint_id, series_id, kind, source_path, "
    "dst_path, content_sha256, content_text, source_url, size_bytes, mtime_ms, "
    "state, created_at_ms, updated_at_ms FROM strm_artifacts"
)


def _to_artifact(row: RowMapping) -> StrmArtifact:
    return StrmArtifact(
        id=int(row["id"]),
        library_id=int(row["library_id"]),
        endpoint_id=int(row["endpoint_id"]),
        series_id=int(row["series_id"]) if row["series_id"] is not None else None,
        kind=str(row["kind"]),
        source_path=str(row["source_path"]) if row["source_path"] is not None else None,
        dst_path=str(row["dst_path"]),
        content_sha256=(
            str(row["content_sha256"]) if row["content_sha256"] is not None else None
        ),
        content_text=(
            str(row["content_text"]) if row["content_text"] is not None else None
        ),
        source_url=str(row["source_url"]) if row["source_url"] is not None else None,
        size_bytes=int(row["size_bytes"]) if row["size_bytes"] is not None else None,
        mtime_ms=int(row["mtime_ms"]) if row["mtime_ms"] is not None else None,
        state=str(row["state"]),
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
    )


class StrmArtifactRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def list_by_library(
        self, library_id: int, *, states: list[str] | None = None
    ) -> list[StrmArtifact]:
        statement = f"{_SELECT} WHERE library_id = :library_id"
        params: dict[str, object] = {"library_id": library_id}
        if states is not None:
            statement += " AND state IN :states"
            params["states"] = states
        statement += " ORDER BY id"
        with self._db.read() as connection:
            query = text(statement)
            if states is not None:
                query = query.bindparams(bindparam("states", expanding=True))
            rows = connection.execute(query, params).mappings().all()
        return [_to_artifact(row) for row in rows]

    def get_by_dst(self, library_id: int, dst_path: str) -> StrmArtifact | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(
                        f"{_SELECT} WHERE library_id = :library_id "
                        "AND dst_path_key = :dst_path_key"
                    ),
                    {"library_id": library_id, "dst_path_key": path_key(dst_path)},
                )
                .mappings()
                .first()
            )
        return _to_artifact(row) if row is not None else None

    def upsert(
        self,
        *,
        library_id: int,
        endpoint_id: int,
        series_id: int | None,
        kind: str,
        source_path: str | None,
        dst_path: str,
        content_sha256: str | None,
        content_text: str | None,
        source_url: str | None,
        size_bytes: int | None,
        mtime_ms: int | None,
        state: str,
        now_ms: int,
    ) -> StrmArtifact:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "INSERT INTO strm_artifacts "
                        "(library_id, endpoint_id, series_id, kind, source_path, "
                        "dst_path, dst_path_key, content_sha256, content_text, "
                        "source_url, size_bytes, mtime_ms, state, "
                        "created_at_ms, updated_at_ms) "
                        "VALUES (:library_id, :endpoint_id, :series_id, :kind, "
                        ":source_path, :dst_path, :dst_path_key, :content_sha256, "
                        ":content_text, :source_url, :size_bytes, :mtime_ms, :state, "
                        ":now_ms, :now_ms) "
                        "ON CONFLICT(library_id, dst_path_key) DO UPDATE SET "
                        "endpoint_id = excluded.endpoint_id, "
                        "series_id = excluded.series_id, "
                        "kind = excluded.kind, "
                        "source_path = excluded.source_path, "
                        "dst_path = excluded.dst_path, "
                        "content_sha256 = excluded.content_sha256, "
                        "content_text = excluded.content_text, "
                        "source_url = excluded.source_url, "
                        "size_bytes = excluded.size_bytes, "
                        "mtime_ms = excluded.mtime_ms, "
                        "state = excluded.state, "
                        "updated_at_ms = excluded.updated_at_ms "
                        "RETURNING id, library_id, endpoint_id, series_id, kind, "
                        "source_path, dst_path, content_sha256, content_text, "
                        "source_url, size_bytes, mtime_ms, state, "
                        "created_at_ms, updated_at_ms"
                    ),
                    {
                        "library_id": library_id,
                        "endpoint_id": endpoint_id,
                        "series_id": series_id,
                        "kind": kind,
                        "source_path": source_path,
                        "dst_path": dst_path,
                        "dst_path_key": path_key(dst_path),
                        "content_sha256": content_sha256,
                        "content_text": content_text,
                        "source_url": source_url,
                        "size_bytes": size_bytes,
                        "mtime_ms": mtime_ms,
                        "state": state,
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .one()
            )
        return _to_artifact(row)

    def update_content(
        self,
        artifact_id: int,
        *,
        content_sha256: str | None,
        content_text: str | None,
        source_url: str | None,
        size_bytes: int | None,
        mtime_ms: int | None,
        now_ms: int,
    ) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE strm_artifacts SET "
                    "content_sha256 = :content_sha256, content_text = :content_text, "
                    "source_url = :source_url, size_bytes = :size_bytes, "
                    "mtime_ms = :mtime_ms, updated_at_ms = :now_ms "
                    "WHERE id = :artifact_id"
                ),
                {
                    "artifact_id": artifact_id,
                    "content_sha256": content_sha256,
                    "content_text": content_text,
                    "source_url": source_url,
                    "size_bytes": size_bytes,
                    "mtime_ms": mtime_ms,
                    "now_ms": now_ms,
                },
            )

    def set_state(self, artifact_id: int, state: str, now_ms: int) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE strm_artifacts SET state = :state, updated_at_ms = :now_ms "
                    "WHERE id = :artifact_id"
                ),
                {"artifact_id": artifact_id, "state": state, "now_ms": now_ms},
            )

    def mark_unregistered(self, library_id: int, now_ms: int) -> int:
        with self._db.write() as connection:
            result = connection.execute(
                text(
                    "UPDATE strm_artifacts SET state = 'unregistered', "
                    "updated_at_ms = :now_ms "
                    "WHERE library_id = :library_id AND state = 'active'"
                ),
                {"library_id": library_id, "now_ms": now_ms},
            )
        return int(result.rowcount or 0)

    def count_active_by_library(self, library_id: int) -> int:
        with self._db.read() as connection:
            value = connection.execute(
                text(
                    "SELECT count(*) FROM strm_artifacts "
                    "WHERE library_id = :library_id AND state = 'active'"
                ),
                {"library_id": library_id},
            ).scalar_one()
        return int(value)

    def delete_by_library(self, library_id: int) -> None:
        with self._db.write() as connection:
            connection.execute(
                text("DELETE FROM strm_artifacts WHERE library_id = :library_id"),
                {"library_id": library_id},
            )
