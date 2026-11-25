from __future__ import annotations

from sqlalchemy import text

from app.adapters.db.engine import Database
from app.domain.models.library_stats import LibraryStats

_STATS_SQL = (
    "SELECT l.id AS library_id, "
    "(SELECT count(*) FROM series s WHERE s.library_id = l.id) AS series, "
    "(SELECT count(*) FROM episodes e "
    " JOIN seasons sea ON sea.id = e.season_id "
    " JOIN series s2 ON s2.id = sea.series_id "
    " WHERE s2.library_id = l.id) AS episodes, "
    "(SELECT count(*) FROM media_files mf "
    " WHERE mf.library_id = l.id AND mf.parse_state = 'unrecognized' "
    " AND mf.index_state = 'active') AS unrecognized, "
    "(SELECT count(*) FROM series s3 "
    " WHERE s3.library_id = l.id "
    " AND s3.match_state IN ('unmatched', 'low_confidence', 'matched')) "
    "AS review_pending, "
    "(SELECT count(*) FROM media_files mf2 "
    " WHERE mf2.library_id = l.id AND mf2.index_state = 'missing') AS missing_files "
    "FROM libraries l"
)


def _to_stats(row) -> LibraryStats:  # type: ignore[no-untyped-def]
    return LibraryStats(
        series=int(row["series"]),
        episodes=int(row["episodes"]),
        unrecognized=int(row["unrecognized"]),
        review_pending=int(row["review_pending"]),
        missing_files=int(row["missing_files"]),
    )


class LibraryStatsRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def for_library(self, library_id: int) -> LibraryStats:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(f"{_STATS_SQL} WHERE l.id = :library_id"),
                    {"library_id": library_id},
                )
                .mappings()
                .first()
            )
        return _to_stats(row) if row is not None else LibraryStats()

    def for_all(self) -> dict[int, LibraryStats]:
        with self._db.read() as connection:
            rows = connection.execute(text(_STATS_SQL)).mappings().all()
        return {int(row["library_id"]): _to_stats(row) for row in rows}
