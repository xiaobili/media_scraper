from __future__ import annotations

from sqlalchemy import text

from app.adapters.db.engine import Database
from app.domain.models.session import SessionRecord


class SessionRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def create(self, session: SessionRecord, now_ms: int) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "INSERT INTO sessions "
                    "(id, user_id, csrf_token, created_at_ms, last_seen_at_ms, expires_at_ms) "
                    "VALUES (:id, :user_id, :csrf_token, :now_ms, :now_ms, :expires_at_ms)"
                ),
                {
                    "id": session.id,
                    "user_id": session.user_id,
                    "csrf_token": session.csrf_token,
                    "now_ms": now_ms,
                    "expires_at_ms": session.expires_at_ms,
                },
            )

    def find_valid(self, session_id: str, now_ms: int) -> SessionRecord | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT id, user_id, csrf_token, expires_at_ms "
                        "FROM sessions "
                        "WHERE id = :session_id "
                        "AND revoked_at_ms IS NULL "
                        "AND expires_at_ms > :now_ms"
                    ),
                    {"session_id": session_id, "now_ms": now_ms},
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return SessionRecord(
            id=str(row["id"]),
            user_id=int(row["user_id"]),
            csrf_token=str(row["csrf_token"]),
            expires_at_ms=int(row["expires_at_ms"]),
        )

    def revoke(self, session_id: str, now_ms: int) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE sessions SET revoked_at_ms = :now_ms "
                    "WHERE id = :session_id AND revoked_at_ms IS NULL"
                ),
                {"session_id": session_id, "now_ms": now_ms},
            )

    def revoke_others(self, user_id: int, keep_session_id: str, now_ms: int) -> int:
        with self._db.write() as connection:
            result = connection.execute(
                text(
                    "UPDATE sessions SET revoked_at_ms = :now_ms "
                    "WHERE user_id = :user_id AND id <> :keep_session_id "
                    "AND revoked_at_ms IS NULL"
                ),
                {
                    "user_id": user_id,
                    "keep_session_id": keep_session_id,
                    "now_ms": now_ms,
                },
            )
        return int(result.rowcount or 0)

    def touch(self, session_id: str, now_ms: int) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE sessions SET last_seen_at_ms = :now_ms "
                    "WHERE id = :session_id AND revoked_at_ms IS NULL"
                ),
                {"session_id": session_id, "now_ms": now_ms},
            )
