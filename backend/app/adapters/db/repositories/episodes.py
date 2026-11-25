from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.adapters.db.engine import Database
from app.domain.models.episode import Episode


def _to_episode(row: RowMapping) -> Episode:
    return Episode(
        id=int(row["id"]),
        season_id=int(row["season_id"]),
        episode_number=int(row["episode_number"]),
        provider_episode_id=(
            str(row["provider_episode_id"])
            if row["provider_episode_id"] is not None
            else None
        ),
        title=str(row["title"]) if row["title"] is not None else None,
        overview=str(row["overview"]) if row["overview"] is not None else None,
        air_date=str(row["air_date"]) if row["air_date"] is not None else None,
        runtime_minutes=(
            int(row["runtime_minutes"]) if row["runtime_minutes"] is not None else None
        ),
        still_url=str(row["still_url"]) if row["still_url"] is not None else None,
        rating=float(row["rating"]) if row["rating"] is not None else None,
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
    )


class EpisodeRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def list_by_series(self, series_id: int) -> list[Episode]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(
                        "SELECT e.id, e.season_id, e.episode_number, e.provider_episode_id, "
                        "e.title, e.overview, e.air_date, e.runtime_minutes, e.still_url, "
                        "e.rating, e.created_at_ms, e.updated_at_ms "
                        "FROM episodes e JOIN seasons s ON s.id = e.season_id "
                        "WHERE s.series_id = :series_id "
                        "ORDER BY s.season_number, e.episode_number"
                    ),
                    {"series_id": series_id},
                )
                .mappings()
                .all()
            )
        return [_to_episode(row) for row in rows]
