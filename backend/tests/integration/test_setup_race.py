from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app.adapters.db.engine import Database
from app.adapters.db.repositories.sessions import SessionRepository
from app.adapters.db.repositories.users import UserRepository
from app.adapters.security import PasswordService
from app.application.auth_service import AuthService
from app.config import Settings
from app.errors import Conflict

WORKERS = 8
RACE_PASSWORD_PREFIX = "race-password-"


class BarrierPasswordService(PasswordService):
    """Hold every racing setup call until all of them have hashed."""

    def __init__(self, barrier: threading.Barrier) -> None:
        super().__init__(time_cost=1, memory_cost=1024, parallelism=1)
        self._barrier = barrier

    def hash(self, password: str) -> str:
        if password.startswith(RACE_PASSWORD_PREFIX):
            self._barrier.wait(timeout=10)
        return super().hash(password)


class CountingPasswordService(PasswordService):
    def __init__(self) -> None:
        super().__init__(time_cost=1, memory_cost=1024, parallelism=1)
        self.setup_hashes = 0

    def hash(self, password: str) -> str:
        if password != "not-a-real-password":
            self.setup_hashes += 1
        return super().hash(password)


def make_settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        argon2_time_cost=1,
        argon2_memory_cost=1024,
        argon2_parallelism=1,
    )


def make_database(tmp_path: Path) -> Database:
    settings = make_settings(tmp_path)
    settings.ensure_data_dir()
    database = Database(settings.resolved_database_url)
    database.initialize()
    return database


def test_create_first_inserts_only_once(tmp_path: Path) -> None:
    database = make_database(tmp_path)
    users = UserRepository(database)

    first = users.create_first("admin", "hash", 1)
    second = users.create_first("other", "hash", 2)

    assert first is not None
    assert first.username == "admin"
    assert second is None
    assert users.count() == 1
    database.close()


def test_concurrent_first_setup_creates_exactly_one_admin(tmp_path: Path) -> None:
    database = make_database(tmp_path)
    users = UserRepository(database)
    settings = make_settings(tmp_path)
    service = AuthService(
        users=users,
        sessions=SessionRepository(database),
        passwords=BarrierPasswordService(threading.Barrier(WORKERS)),
        settings=settings,
    )

    def attempt(index: int) -> bool:
        try:
            service.setup(f"admin-{index}", f"{RACE_PASSWORD_PREFIX}{index}")
        except Conflict:
            return False
        return True

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(attempt, range(WORKERS)))

    assert sum(results) == 1
    assert results.count(False) == WORKERS - 1
    assert users.count() == 1
    database.close()


def test_setup_after_initialization_does_not_hash_password(tmp_path: Path) -> None:
    database = make_database(tmp_path)
    passwords = CountingPasswordService()
    service = AuthService(
        users=UserRepository(database),
        sessions=SessionRepository(database),
        passwords=passwords,
        settings=make_settings(tmp_path),
    )
    service.setup("admin", "first-password")
    assert passwords.setup_hashes == 1

    with pytest.raises(Conflict):
        service.setup("second", "second-password")

    assert passwords.setup_hashes == 1
    database.close()
