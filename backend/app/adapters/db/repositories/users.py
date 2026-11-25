from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.adapters.db.engine import Database
from app.domain.models.user import User, UserCredentials
from app.errors import Conflict


class UserRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def count(self) -> int:
        with self._db.read() as connection:
            value = connection.execute(text("SELECT count(*) FROM users")).scalar_one()
        return int(value)

    def create(self, username: str, password_hash: str, now_ms: int) -> User:
        try:
            with self._db.write() as connection:
                row = (
                    connection.execute(
                        text(
                            "INSERT INTO users "
                            "(username, password_hash, password_changed_at_ms, "
                            "created_at_ms, updated_at_ms) "
                            "VALUES (:username, :password_hash, :now_ms, :now_ms, :now_ms) "
                            "RETURNING id, username, created_at_ms"
                        ),
                        {
                            "username": username,
                            "password_hash": password_hash,
                            "now_ms": now_ms,
                        },
                    )
                    .mappings()
                    .one()
                )
        except IntegrityError as exc:
            raise Conflict("用户名已存在") from exc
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
