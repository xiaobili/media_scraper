from __future__ import annotations

import os
import sqlite3
import subprocess
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENTRYPOINT = BACKEND_ROOT / "entrypoint.sh"


def run_entrypoint(
    tmp_path: Path,
    *command: str,
    **env_overrides: str,
) -> subprocess.CompletedProcess[str]:
    data_dir = tmp_path / "data"
    environment = {
        **os.environ,
        "PUID": str(os.getuid()),
        "PGID": str(os.getgid()),
        "MS_DATA_DIR": str(data_dir),
        "MS_DATABASE_URL": f"sqlite+pysqlite:///{data_dir / 'media_scraper.db'}",
        "HOME": str(tmp_path),
    }
    environment.update(env_overrides)
    args = command or (".venv/bin/python", "-c", "print('entrypoint-ready')")
    return subprocess.run(
        ["sh", str(ENTRYPOINT), *args],
        cwd=BACKEND_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_entrypoint_applies_migrations_and_execs_command(tmp_path: Path) -> None:
    result = run_entrypoint(tmp_path)

    assert result.returncode == 0, result.stderr
    assert "entrypoint-ready" in result.stdout

    database = tmp_path / "data" / "media_scraper.db"
    connection = sqlite3.connect(database)
    try:
        revision = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    finally:
        connection.close()
    assert revision == ("0004_library_execution_settings",)


@pytest.mark.parametrize("variable", ["PUID", "PGID"])
def test_entrypoint_rejects_non_numeric_ids(tmp_path: Path, variable: str) -> None:
    result = run_entrypoint(tmp_path, **{variable: "abc"})

    assert result.returncode != 0
    assert variable in result.stderr


@pytest.mark.parametrize("variable", ["PUID", "PGID"])
def test_entrypoint_rejects_root_ids(tmp_path: Path, variable: str) -> None:
    result = run_entrypoint(tmp_path, **{variable: "0"})

    assert result.returncode != 0
    assert "greater than 0" in result.stderr


@pytest.mark.skipif(os.getuid() == 0, reason="root path drops privileges instead")
def test_entrypoint_rejects_mismatched_runtime_ids(tmp_path: Path) -> None:
    result = run_entrypoint(tmp_path, PUID=str(os.getuid() + 1))

    assert result.returncode != 0
    assert "PUID:PGID" in result.stderr
