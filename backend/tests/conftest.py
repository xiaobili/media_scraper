from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

PASSWORD = "correct horse battery"


def make_settings(tmp_path: Path, **overrides: object) -> Settings:
    values: dict[str, object] = {
        "data_dir": tmp_path / "data",
        "argon2_time_cost": 1,
        "argon2_memory_cost": 1024,
        "argon2_parallelism": 1,
        "login_max_attempts": 10,
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def app(tmp_path: Path):
    return create_app(make_settings(tmp_path))


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_client(client: TestClient) -> TestClient:
    response = client.post(
        "/api/v1/setup",
        json={"username": "admin", "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200, me.text
    client.headers["X-CSRF-Token"] = me.json()["data"]["csrf_token"]
    return client


@pytest.fixture
def auth_client_without_csrf(client: TestClient) -> TestClient:
    response = client.post(
        "/api/v1/setup",
        json={"username": "admin", "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return client


@pytest.fixture
def media_root(tmp_path: Path) -> Path:
    root = tmp_path / "media"
    root.mkdir()
    return root


def wait_for_task(
    client: TestClient, task_id: int, timeout: float = 5.0
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/tasks/{task_id}")
        assert response.status_code == 200, response.text
        task = response.json()["data"]
        if task["status"] in {"succeeded", "partial", "failed", "canceled"}:
            return task
        time.sleep(0.05)
    raise AssertionError(f"task {task_id} did not finish in {timeout}s")
