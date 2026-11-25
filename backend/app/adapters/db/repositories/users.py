from __future__ import annotations

from sqlalchemy import text

from app.adapters.db.engine import Database
from app.domain.models.user import User, UserCredentials


class UserRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def count(self) -> int:
        with self._db.read() as connection:
            value = connection.execute(text("SELECT count(*) FROM users")).scalar_one()
        return int(value)

    def create_first(self, username: str, password_hash: str, now_ms: int) -> User | None:
        """Insert the first user atomically, or return None if one already exists.

        The existence check and the insert are one statement, so concurrent
        first-run setup requests cannot both create an administrator.
        """
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "INSERT INTO users "
                        "(username, password_hash, password_changed_at_ms, "
                        "created_at_ms, updated_at_ms) "
                        "SELECT :username, :password_hash, :now_ms, :now_ms, :now_ms "
                        "WHERE NOT EXISTS (SELECT 1 FROM users) "
                        "RETURNING id, username, created_at_ms"
                    ),
                    {
                        "username": username,
                        "password_hash": password_hash,
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return User(
            id=int(row["id"]),
            username=str(row["username"]),
            created_at_ms=int(row["created_at_ms"]),
        )

    def find_by_username(self, username: str) -> UserCredentials | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT id, username, created_at_ms, password_hash "
                        "FROM users WHERE username = :username"
                    ),
                    {"username": username},
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return UserCredentials(
            user=User(
                id=int(row["id"]),
                username=str(row["username"]),
                created_at_ms=int(row["created_at_ms"]),
            ),
            password_hash=str(row["password_hash"]),
        )

    def find_by_id(self, user_id: int) -> User | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text("SELECT id, username, created_at_ms FROM users WHERE id = :user_id"),
                    {"user_id": user_id},
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return User(
            id=int(row["id"]),
            username=str(row["username"]),
            created_at_ms=int(row["created_at_ms"]),
        )

    def find_credentials_by_id(self, user_id: int) -> UserCredentials | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT id, username, created_at_ms, password_hash "
                        "FROM users WHERE id = :user_id"
                    ),
                    {"user_id": user_id},
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return UserCredentials(
            user=User(
                id=int(row["id"]),
                username=str(row["username"]),
                created_at_ms=int(row["created_at_ms"]),
            ),
            password_hash=str(row["password_hash"]),
        )

    def update_password(self, user_id: int, password_hash: str, now_ms: int) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE users SET password_hash = :password_hash, "
                    "password_changed_at_ms = :now_ms, updated_at_ms = :now_ms "
                    "WHERE id = :user_id"
                ),
                {
                    "user_id": user_id,
                    "password_hash": password_hash,
                    "now_ms": now_ms,
                },
            )
