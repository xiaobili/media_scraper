from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.adapters.db.engine import Database
from app.domain.models.season import Season


def _to_season(row: RowMapping) -> Season:
    return Season(
        id=int(row["id"]),
        series_id=int(row["series_id"]),
        season_number=int(row["season_number"]),
        provider_season_id=(
            str(row["provider_season_id"]) if row["provider_season_id"] is not None else None
        ),
        name=str(row["name"]) if row["name"] is not None else None,
        overview=str(row["overview"]) if row["overview"] is not None else None,
        air_date=str(row["air_date"]) if row["air_date"] is not None else None,
        poster_url=str(row["poster_url"]) if row["poster_url"] is not None else None,
        episode_count=(
            int(row["episode_count"]) if row["episode_count"] is not None else None
        ),
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
    )


class SeasonRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def list_by_series(self, series_id: int) -> list[Season]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(
                        "SELECT id, series_id, season_number, provider_season_id, name, "
                        "overview, air_date, poster_url, episode_count, "
                        "created_at_ms, updated_at_ms FROM seasons "
                        "WHERE series_id = :series_id ORDER BY season_number"
                    ),
                    {"series_id": series_id},
                )
                .mappings()
                .all()
            )
        return [_to_season(row) for row in rows]
