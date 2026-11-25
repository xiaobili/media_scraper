from __future__ import annotations

import json
import re

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Connection, RowMapping

from app.adapters.db.engine import Database
from app.domain.models.series import Series
from app.domain.values.media_type import MediaType
from app.domain.values.metadata import Actor, SeriesMetadata
from app.domain.values.paths import path_key, title_key

_COLUMNS = (
    "id, library_id, folder_path, parsed_title, parsed_year, media_type, "
    "provider, provider_subject_id, match_state, confidence, title, original_title, "
    "overview, premiered_date, status, rating, votes, genres_json, studios_json, "
    "actors_json, external_ids_json, poster_url, fanart_url, total_seasons, "
    "total_episodes, last_scraped_at_ms, created_at_ms, updated_at_ms"
)
_SELECT = f"SELECT {_COLUMNS} FROM series"


def _to_series(row: RowMapping) -> Series:
    return Series(
        id=int(row["id"]),
        library_id=int(row["library_id"]),
        folder_path=str(row["folder_path"]),
        parsed_title=str(row["parsed_title"]),
        parsed_year=int(row["parsed_year"]) if row["parsed_year"] is not None else None,
        media_type=MediaType(str(row["media_type"])),
        provider=str(row["provider"]) if row["provider"] is not None else None,
        provider_subject_id=(
            str(row["provider_subject_id"])
            if row["provider_subject_id"] is not None
            else None
        ),
        match_state=str(row["match_state"]),
        confidence=float(row["confidence"]) if row["confidence"] is not None else None,
        title=str(row["title"]) if row["title"] is not None else None,
        original_title=(
            str(row["original_title"]) if row["original_title"] is not None else None
        ),
        overview=str(row["overview"]) if row["overview"] is not None else None,
        premiered_date=(
            str(row["premiered_date"]) if row["premiered_date"] is not None else None
        ),
        status=str(row["status"]) if row["status"] is not None else None,
        rating=float(row["rating"]) if row["rating"] is not None else None,
        votes=int(row["votes"]) if row["votes"] is not None else None,
        genres=list(json.loads(row["genres_json"])),
        studios=list(json.loads(row["studios_json"])),
        actors=[
            Actor(
                name=str(item.get("name", "")),
                role=str(item["role"]) if item.get("role") is not None else None,
                thumb_url=(
                    str(item["thumb_url"]) if item.get("thumb_url") is not None else None
                ),
                order=int(item["order"]) if item.get("order") is not None else None,
            )
            for item in json.loads(row["actors_json"])
            if isinstance(item, dict)
        ],
        external_ids=dict(json.loads(row["external_ids_json"])),
        poster_url=str(row["poster_url"]) if row["poster_url"] is not None else None,
        fanart_url=str(row["fanart_url"]) if row["fanart_url"] is not None else None,
        total_seasons=(
            int(row["total_seasons"]) if row["total_seasons"] is not None else None
        ),
        total_episodes=(
            int(row["total_episodes"]) if row["total_episodes"] is not None else None
        ),
        last_scraped_at_ms=(
            int(row["last_scraped_at_ms"])
            if row["last_scraped_at_ms"] is not None
            else None
        ),
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
    )


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _valid_date(value: str | None) -> str | None:
    if value and _DATE_RE.match(value):
        return value
    return None


class SeriesRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def upsert(
        self,
        *,
        library_id: int,
        folder_path: str,
        parsed_title: str,
        parsed_year: int | None,
        media_type: MediaType,
        parse_confidence: float,
        now_ms: int,
        connection: Connection | None = None,
    ) -> Series:
        if connection is not None:
            return self._upsert(
                connection,
                library_id=library_id,
                folder_path=folder_path,
                parsed_title=parsed_title,
                parsed_year=parsed_year,
                media_type=media_type,
                parse_confidence=parse_confidence,
                now_ms=now_ms,
            )
        with self._db.write() as own:
            return self._upsert(
                own,
                library_id=library_id,
                folder_path=folder_path,
                parsed_title=parsed_title,
                parsed_year=parsed_year,
                media_type=media_type,
                parse_confidence=parse_confidence,
                now_ms=now_ms,
            )

    def _upsert(
        self,
        connection: Connection,
        *,
        library_id: int,
        folder_path: str,
        parsed_title: str,
        parsed_year: int | None,
        media_type: MediaType,
        parse_confidence: float,
        now_ms: int,
    ) -> Series:
        row = (
            connection.execute(
                text(
                    "INSERT INTO series "
                    "(library_id, folder_path, folder_path_key, parsed_title, "
                    "parsed_title_key, parsed_year, parse_confidence, media_type, "
                    "match_state, created_at_ms, updated_at_ms) "
                    "VALUES (:library_id, :folder_path, :folder_path_key, :parsed_title, "
                    ":parsed_title_key, :parsed_year, :parse_confidence, :media_type, "
                    "'unmatched', :now_ms, :now_ms) "
                    "ON CONFLICT(library_id, folder_path_key, parsed_title_key) "
                    "DO UPDATE SET parsed_year = excluded.parsed_year, "
                    "parse_confidence = excluded.parse_confidence, "
                    "media_type = excluded.media_type, "
                    "updated_at_ms = excluded.updated_at_ms, "
                    "row_version = row_version + 1 "
                    "RETURNING id, library_id, folder_path, parsed_title, parsed_year, "
                    "media_type, provider, provider_subject_id, match_state, confidence, "
                    "title, original_title, overview, premiered_date, status, rating, "
                    "votes, genres_json, studios_json, actors_json, external_ids_json, "
                    "poster_url, "
                    "fanart_url, total_seasons, total_episodes, last_scraped_at_ms, "
                    "created_at_ms, updated_at_ms"
                ),
                {
                    "library_id": library_id,
                    "folder_path": folder_path,
                    "folder_path_key": path_key(folder_path),
                    "parsed_title": parsed_title,
                    "parsed_title_key": title_key(parsed_title),
                    "parsed_year": parsed_year,
                    "parse_confidence": parse_confidence,
                    "media_type": str(media_type),
                    "now_ms": now_ms,
                },
            )
            .mappings()
            .one()
        )
        return _to_series(row)

    def update_match(
        self,
        series_id: int,
        *,
        provider: str,
        subject_id: str,
        match_state: str,
        confidence: float,
        now_ms: int,
        connection: Connection | None = None,
    ) -> Series:
        statement = text(
            "UPDATE series SET provider = :provider, "
            "provider_subject_id = :subject_id, match_state = :match_state, "
            "confidence = :confidence, updated_at_ms = :now_ms, "
            "row_version = row_version + 1 WHERE id = :series_id "
            f"RETURNING {_COLUMNS}"
        )
        params = {
            "series_id": series_id,
            "provider": provider,
            "subject_id": subject_id,
            "match_state": match_state,
            "confidence": confidence,
            "now_ms": now_ms,
        }
        if connection is not None:
            row = connection.execute(statement, params).mappings().one()
            return _to_series(row)
        with self._db.write() as own:
            row = own.execute(statement, params).mappings().one()
            return _to_series(row)

    def clear_match(self, series_id: int, now_ms: int) -> Series:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "UPDATE series SET provider = NULL, provider_subject_id = NULL, "
                        "match_state = 'unmatched', confidence = NULL, "
                        "updated_at_ms = :now_ms, row_version = row_version + 1 "
                        "WHERE id = :series_id "
                        f"RETURNING {_COLUMNS}"
                    ),
                    {"series_id": series_id, "now_ms": now_ms},
                )
                .mappings()
                .one()
            )
        return _to_series(row)

    def set_ignored(self, series_id: int, ignored: bool, now_ms: int) -> Series:
        if ignored:
            match_state_sql = "'ignored'"
        else:
            match_state_sql = (
                "CASE WHEN provider IS NOT NULL AND provider_subject_id IS NOT NULL "
                "THEN 'matched' ELSE 'unmatched' END"
            )
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "UPDATE series SET "
                        f"match_state = {match_state_sql}, "
                        "updated_at_ms = :now_ms, row_version = row_version + 1 "
                        "WHERE id = :series_id "
                        f"RETURNING {_COLUMNS}"
                    ),
                    {"series_id": series_id, "now_ms": now_ms},
                )
                .mappings()
                .one()
            )
        return _to_series(row)

    def replace_metadata(
        self,
        series_id: int,
        metadata: SeriesMetadata,
        now_ms: int,
    ) -> Series:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE series SET provider = :provider, "
                    "provider_subject_id = :subject_id, title = :title, "
                    "original_title = :original_title, overview = :overview, "
                    "premiered_date = :premiered_date, status = :status, "
                    "rating = :rating, votes = :votes, genres_json = :genres_json, "
                    "studios_json = :studios_json, actors_json = :actors_json, "
                    "external_ids_json = :external_ids_json, poster_url = :poster_url, "
                    "fanart_url = :fanart_url, total_seasons = :total_seasons, "
                    "total_episodes = :total_episodes, last_scraped_at_ms = :now_ms, "
                    "updated_at_ms = :now_ms, row_version = row_version + 1, "
                    "match_state = CASE WHEN match_state = 'unmatched' "
                    "THEN 'matched' ELSE match_state END "
                    "WHERE id = :series_id"
                ),
                {
                    "series_id": series_id,
                    "provider": metadata.provider,
                    "subject_id": metadata.subject_id,
                    "title": metadata.title,
                    "original_title": metadata.original_title,
                    "overview": metadata.overview,
                    "premiered_date": _valid_date(metadata.premiered_date),
                    "status": metadata.status,
                    "rating": metadata.rating,
                    "votes": metadata.votes,
                    "genres_json": json.dumps(list(metadata.genres), ensure_ascii=False),
                    "studios_json": json.dumps(list(metadata.studios), ensure_ascii=False),
                    "actors_json": json.dumps(
                        [
                            {
                                "name": actor.name,
                                "role": actor.role,
                                "thumb_url": actor.thumb_url,
                                "order": actor.order,
                            }
                            for actor in metadata.actors
                        ],
                        ensure_ascii=False,
                    ),
                    "external_ids_json": json.dumps(
                        metadata.external_ids, ensure_ascii=False
                    ),
                    "poster_url": metadata.poster_url,
                    "fanart_url": metadata.fanart_url,
                    "total_seasons": metadata.total_seasons,
                    "total_episodes": metadata.total_episodes,
                    "now_ms": now_ms,
                },
            )
            connection.execute(
                text("DELETE FROM seasons WHERE series_id = :series_id"),
                {"series_id": series_id},
            )
            for season in metadata.seasons:
                season_row = (
                    connection.execute(
                        text(
                            "INSERT INTO seasons "
                            "(series_id, season_number, provider_season_id, name, "
                            "overview, air_date, poster_url, episode_count, "
                            "created_at_ms, updated_at_ms) "
                            "VALUES (:series_id, :season_number, :provider_season_id, "
                            ":name, :overview, :air_date, :poster_url, :episode_count, "
                            ":now_ms, :now_ms) RETURNING id"
                        ),
                        {
                            "series_id": series_id,
                            "season_number": season.season_number,
                            "provider_season_id": season.provider_season_id,
                            "name": season.name,
                            "overview": season.overview,
                            "air_date": _valid_date(season.air_date),
                            "poster_url": season.poster_url,
                            "episode_count": len(season.episodes),
                            "now_ms": now_ms,
                        },
                    )
                    .mappings()
                    .one()
                )
                season_id = int(season_row["id"])
                for episode in season.episodes:
                    connection.execute(
                        text(
                            "INSERT INTO episodes "
                            "(season_id, episode_number, provider_episode_id, title, "
                            "overview, air_date, runtime_minutes, still_url, rating, "
                            "created_at_ms, updated_at_ms) "
                            "VALUES (:season_id, :episode_number, :provider_episode_id, "
                            ":title, :overview, :air_date, :runtime_minutes, "
                            ":still_url, :rating, :now_ms, :now_ms)"
                        ),
                        {
                            "season_id": season_id,
                            "episode_number": episode.episode_number,
                            "provider_episode_id": episode.provider_episode_id,
                            "title": episode.title,
                            "overview": episode.overview,
                            "air_date": _valid_date(episode.air_date),
                            "runtime_minutes": episode.runtime_minutes,
                            "still_url": episode.still_url,
                            "rating": episode.rating,
                            "now_ms": now_ms,
                        },
                    )
            row = (
                connection.execute(
                    text(f"{_SELECT} WHERE id = :series_id"),
                    {"series_id": series_id},
                )
                .mappings()
                .one()
            )
        return _to_series(row)

    def list_page(
        self,
        library_id: int,
        *,
        states: list[str] | None,
        query: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Series], int]:
        where = ["library_id = :library_id"]
        params: dict[str, object] = {
            "library_id": library_id,
            "limit": limit,
            "offset": offset,
        }
        if states:
            where.append("match_state IN :states")
            params["states"] = states
        if query:
            where.append("(parsed_title LIKE :query OR COALESCE(title, '') LIKE :query)")
            params["query"] = f"%{query}%"
        where_sql = " AND ".join(where)
        select_sql = f"{_SELECT} WHERE {where_sql} ORDER BY id LIMIT :limit OFFSET :offset"
        count_sql = f"SELECT count(*) FROM series WHERE {where_sql}"
        with self._db.read() as connection:
            select_statement = text(select_sql)
            count_statement = text(count_sql)
            if states:
                select_statement = select_statement.bindparams(
                    bindparam("states", expanding=True)
                )
                count_statement = count_statement.bindparams(
                    bindparam("states", expanding=True)
                )
            rows = connection.execute(select_statement, params).mappings().all()
            total = connection.execute(count_statement, params).scalar_one()
        return [_to_series(row) for row in rows], int(total)

    def get(self, series_id: int) -> Series | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(f"{_SELECT} WHERE id = :series_id"),
                    {"series_id": series_id},
                )
                .mappings()
                .first()
            )
        return _to_series(row) if row is not None else None

    def count_by_library(self, library_id: int) -> int:
        with self._db.read() as connection:
            value = connection.execute(
                text("SELECT count(*) FROM series WHERE library_id = :library_id"),
                {"library_id": library_id},
            ).scalar_one()
        return int(value)

    def list_by_library(self, library_id: int) -> list[Series]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(f"{_SELECT} WHERE library_id = :library_id ORDER BY id"),
                    {"library_id": library_id},
                )
                .mappings()
                .all()
            )
        return [_to_series(row) for row in rows]
