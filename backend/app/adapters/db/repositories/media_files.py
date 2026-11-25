from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Connection, RowMapping

from app.adapters.db.engine import Database
from app.domain.models.media_file import MediaFile
from app.domain.values.paths import path_key

_SELECT = (
    "SELECT id, library_id, endpoint_id, series_id, path, parent_path, name, ext, "
    "size_bytes, mtime_ms, season_number, episode_start, episode_end, "
    "episode_title_hint, quality, source_tag, video_codec, audio_codec, "
    "release_group, subtitle_language, version, parse_state, parse_confidence, "
    "index_state, last_scan_task_id, created_at_ms, updated_at_ms FROM media_files"
)

_RETURNING = (
    "RETURNING id, library_id, endpoint_id, series_id, path, parent_path, name, ext, "
    "size_bytes, mtime_ms, season_number, episode_start, episode_end, "
    "episode_title_hint, quality, source_tag, video_codec, audio_codec, "
    "release_group, subtitle_language, version, parse_state, parse_confidence, "
    "index_state, last_scan_task_id, created_at_ms, updated_at_ms"
)


@dataclass(frozen=True, slots=True)
class IndexedFileState:
    size_bytes: int
    mtime_ms: int
    parse_state: str
    index_state: str


def _to_media_file(row: RowMapping) -> MediaFile:
    def optional_int(key: str) -> int | None:
        value = row[key]
        return int(value) if value is not None else None

    def optional_text(key: str) -> str | None:
        value = row[key]
        return str(value) if value is not None else None

    return MediaFile(
        id=int(row["id"]),
        library_id=int(row["library_id"]),
        endpoint_id=int(row["endpoint_id"]),
        series_id=optional_int("series_id"),
        path=str(row["path"]),
        parent_path=str(row["parent_path"]),
        name=str(row["name"]),
        ext=str(row["ext"]),
        size_bytes=int(row["size_bytes"]),
        mtime_ms=int(row["mtime_ms"]),
        season_number=optional_int("season_number"),
        episode_start=optional_int("episode_start"),
        episode_end=optional_int("episode_end"),
        episode_title_hint=optional_text("episode_title_hint"),
        quality=optional_text("quality"),
        source_tag=optional_text("source_tag"),
        video_codec=optional_text("video_codec"),
        audio_codec=optional_text("audio_codec"),
        release_group=optional_text("release_group"),
        subtitle_language=optional_text("subtitle_language"),
        version=optional_int("version"),
        parse_state=str(row["parse_state"]),
        parse_confidence=(
            float(row["parse_confidence"])
            if row["parse_confidence"] is not None
            else None
        ),
        index_state=str(row["index_state"]),
        last_scan_task_id=optional_int("last_scan_task_id"),
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
    )


class MediaFileRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def upsert(
        self,
        *,
        library_id: int,
        endpoint_id: int,
        series_id: int | None,
        path: str,
        parent_path: str,
        name: str,
        ext: str,
        size_bytes: int,
        mtime_ms: int,
        season_number: int | None,
        episode_start: int | None,
        episode_end: int | None,
        episode_title_hint: str | None,
        quality: str | None,
        source_tag: str | None,
        video_codec: str | None,
        audio_codec: str | None,
        release_group: str | None,
        subtitle_language: str | None,
        version: int | None,
        parse_state: str,
        parse_confidence: float | None,
        now_ms: int,
        connection: Connection | None = None,
    ) -> MediaFile:
        params = {
            "library_id": library_id,
            "endpoint_id": endpoint_id,
            "series_id": series_id,
            "path": path,
            "path_key": path_key(path),
            "parent_path": parent_path,
            "name": name,
            "ext": ext,
            "size_bytes": size_bytes,
            "mtime_ms": mtime_ms,
            "season_number": season_number,
            "episode_start": episode_start,
            "episode_end": episode_end,
            "episode_title_hint": episode_title_hint,
            "quality": quality,
            "source_tag": source_tag,
            "video_codec": video_codec,
            "audio_codec": audio_codec,
            "release_group": release_group,
            "subtitle_language": subtitle_language,
            "version": version,
            "parse_state": parse_state,
            "parse_confidence": parse_confidence,
            "now_ms": now_ms,
        }
        statement = text(
            "INSERT INTO media_files "
            "(library_id, endpoint_id, series_id, path, path_key, parent_path, name, ext, "
            "size_bytes, mtime_ms, season_number, episode_start, episode_end, "
            "episode_title_hint, quality, source_tag, video_codec, audio_codec, "
            "release_group, subtitle_language, version, parse_state, parse_confidence, "
            "index_state, created_at_ms, updated_at_ms) "
            "VALUES (:library_id, :endpoint_id, :series_id, :path, :path_key, "
            ":parent_path, :name, :ext, :size_bytes, :mtime_ms, :season_number, "
            ":episode_start, :episode_end, :episode_title_hint, :quality, :source_tag, "
            ":video_codec, :audio_codec, :release_group, :subtitle_language, :version, "
            ":parse_state, :parse_confidence, 'active', :now_ms, :now_ms) "
            "ON CONFLICT(endpoint_id, path_key) DO UPDATE SET "
            "library_id = excluded.library_id, series_id = excluded.series_id, "
            "path = excluded.path, parent_path = excluded.parent_path, "
            "name = excluded.name, ext = excluded.ext, "
            "size_bytes = excluded.size_bytes, mtime_ms = excluded.mtime_ms, "
            "season_number = excluded.season_number, "
            "episode_start = excluded.episode_start, episode_end = excluded.episode_end, "
            "episode_title_hint = excluded.episode_title_hint, "
            "quality = excluded.quality, source_tag = excluded.source_tag, "
            "video_codec = excluded.video_codec, audio_codec = excluded.audio_codec, "
            "release_group = excluded.release_group, "
            "subtitle_language = excluded.subtitle_language, version = excluded.version, "
            "parse_state = excluded.parse_state, "
            "parse_confidence = excluded.parse_confidence, index_state = 'active', "
            "updated_at_ms = excluded.updated_at_ms, row_version = row_version + 1 "
            + _RETURNING
        )
        if connection is not None:
            row = connection.execute(statement, params).mappings().one()
            return _to_media_file(row)
        with self._db.write() as own:
            row = own.execute(statement, params).mappings().one()
            return _to_media_file(row)

    def get(self, media_file_id: int) -> MediaFile | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(f"{_SELECT} WHERE id = :media_file_id"),
                    {"media_file_id": media_file_id},
                )
                .mappings()
                .first()
            )
        return _to_media_file(row) if row is not None else None

    def list_by_library(self, library_id: int) -> list[MediaFile]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(f"{_SELECT} WHERE library_id = :library_id ORDER BY id"),
                    {"library_id": library_id},
                )
                .mappings()
                .all()
            )
        return [_to_media_file(row) for row in rows]

    def list_by_series(self, series_id: int) -> list[MediaFile]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(
                        f"{_SELECT} WHERE series_id = :series_id "
                        "ORDER BY season_number, episode_start, path"
                    ),
                    {"series_id": series_id},
                )
                .mappings()
                .all()
            )
        return [_to_media_file(row) for row in rows]

    def list_index_states(self, library_id: int) -> dict[str, IndexedFileState]:
        with self._db.read() as connection:
            rows = connection.execute(
                text(
                    "SELECT path_key, size_bytes, mtime_ms, parse_state, index_state "
                    "FROM media_files WHERE library_id = :library_id"
                ),
                {"library_id": library_id},
            ).all()
        return {
            str(row[0]): IndexedFileState(
                size_bytes=int(row[1]),
                mtime_ms=int(row[2]),
                parse_state=str(row[3]),
                index_state=str(row[4]),
            )
            for row in rows
        }

    def list_active_ids_and_keys(
        self, library_id: int, prefix: str | None = None
    ) -> list[tuple[int, str]]:
        with self._db.read() as connection:
            rows = connection.execute(
                text(
                    "SELECT id, path_key FROM media_files "
                    "WHERE library_id = :library_id AND index_state = 'active'"
                ),
                {"library_id": library_id},
            ).all()
        values = [(int(row[0]), str(row[1])) for row in rows]
        if prefix is None:
            return values
        normalized = prefix.rstrip("/")
        return [
            (media_id, key)
            for media_id, key in values
            if key == normalized or key.startswith(normalized + "/")
        ]

    def count_by_library(self, library_id: int) -> int:
        with self._db.read() as connection:
            value = connection.execute(
                text("SELECT count(*) FROM media_files WHERE library_id = :library_id"),
                {"library_id": library_id},
            ).scalar_one()
        return int(value)

    def mark_missing(
        self,
        ids: Iterable[int],
        now_ms: int,
        connection: Connection | None = None,
    ) -> int:
        values = list(ids)
        if not values:
            return 0
        statement = text(
            "UPDATE media_files SET index_state = 'missing', updated_at_ms = :now_ms, "
            "row_version = row_version + 1 WHERE id IN :ids"
        ).bindparams(bindparam("ids", expanding=True))

        def run(conn: Connection) -> int:
            for start in range(0, len(values), 500):
                conn.execute(statement, {"ids": values[start : start + 500], "now_ms": now_ms})
            return len(values)

        if connection is not None:
            return run(connection)
        with self._db.write() as own:
            return run(own)
