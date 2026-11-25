from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import cast

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Connection
from sqlalchemy.pool import QueuePool

MIN_SQLITE_VERSION = (3, 51, 3)


def _set_sqlite_pragmas(dbapi_connection: object, _connection_record: object) -> None:
    cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
    try:
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.execute("PRAGMA synchronous = NORMAL")
        cursor.execute("PRAGMA busy_timeout = 5000")
    finally:
        cursor.close()


class Database:
    """Small synchronous SQLite gateway with a process-wide write lock."""

    def __init__(self, url: str) -> None:
        self.url = url
        self._closed = False
        self._write_lock = threading.Lock()
        self.engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            poolclass=QueuePool,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,
        )
        event.listen(self.engine, "connect", _set_sqlite_pragmas)
        self.assert_sqlite_version()

    @property
    def version(self) -> str:
        with self.engine.connect() as connection:
            return cast(
                str,
                connection.exec_driver_sql("SELECT sqlite_version()").scalar_one(),
            )

    def assert_sqlite_version(self) -> None:
        parts = tuple(int(part) for part in self.version.split(".")[:3])
        if parts < MIN_SQLITE_VERSION:
            required = ".".join(str(part) for part in MIN_SQLITE_VERSION)
            raise RuntimeError(
                f"SQLite {self.version} is too old; >= {required} is required "
                "to avoid the WAL reset corruption bug."
            )

    def initialize(self) -> None:
        """Create the schema on first start. Migrations take over afterwards."""
        if self._closed:
            raise RuntimeError("database is closed")
        with self.engine.connect() as connection:
            exists = connection.exec_driver_sql(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'"
            ).first()
            connection.commit()
        if exists:
            return
        schema = self.schema_path.read_text(encoding="utf-8")
        with self.engine.connect() as connection:
            raw = connection.connection.driver_connection
            if raw is None:
                raise RuntimeError("SQLite driver did not expose a DBAPI connection")
            raw.executescript(schema)
            connection.commit()

    @property
    def schema_path(self) -> Path:
        return Path(__file__).with_name("schema.sql")

    def check(self) -> bool:
        if self._closed:
            return False
        try:
            with self.engine.connect() as connection:
                connection.exec_driver_sql("SELECT 1").scalar_one()
            return True
        except Exception:
            return False

    @contextmanager
    def read(self) -> Iterator[Connection]:
        if self._closed:
            raise RuntimeError("database is closed")
        with self.engine.connect() as connection:
            yield connection

    @contextmanager
    def write(self) -> Iterator[Connection]:
        if self._closed:
            raise RuntimeError("database is closed")
        with self._write_lock, self.engine.begin() as connection:
            yield connection

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.engine.dispose()


def create_database(url: str) -> Database:
    return Database(url)


__all__ = ["Database", "create_database", "MIN_SQLITE_VERSION"]
