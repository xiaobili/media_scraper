from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.adapters.db.encrypted_data import has_encrypted_credentials
from app.adapters.db.engine import Database
from app.adapters.secrets import SecretCipher
from app.config import Settings
from app.main import create_app
from tests.conftest import make_settings


def _insert_encrypted_source(settings: Settings, blob: bytes) -> None:
    settings.ensure_data_dir()
    database = Database(settings.resolved_database_url)
    database.initialize()
    with database.write() as connection:
        connection.exec_driver_sql(
            "INSERT INTO source_endpoints "
            "(name, type, base_url, auth_mode, username, credentials_enc, "
            "created_at_ms, updated_at_ms) "
            "VALUES ('nas', 'openlist', 'http://nas:5244', 'token', 'admin', ?, 1, 1)",
            (blob,),
        )
    database.close()


def test_has_encrypted_credentials_detects_source_blob(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    settings.ensure_data_dir()
    database = Database(settings.resolved_database_url)
    database.initialize()

    assert has_encrypted_credentials(database) is False

    with database.write() as connection:
        connection.exec_driver_sql(
            "INSERT INTO source_endpoints "
            "(name, type, base_url, auth_mode, username, credentials_enc, "
            "created_at_ms, updated_at_ms) "
            "VALUES ('nas', 'openlist', 'http://nas:5244', 'token', 'admin', ?, 1, 1)",
            (b"\x01encrypted",),
        )

    assert has_encrypted_credentials(database) is True
    database.close()


def test_startup_refuses_regenerated_key_when_encrypted_credentials_exist(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    _insert_encrypted_source(settings, b"\x01encrypted")

    with pytest.raises(RuntimeError, match="加密凭据"), TestClient(create_app(settings)):
        pass

    # The point of the check: no new key is written, so every restart reports
    # the real problem instead of silently decrypting with a wrong key.
    assert not settings.secret_key_path.exists()


def test_startup_persists_generated_key_without_encrypted_credentials(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)

    with TestClient(create_app(settings)) as client:
        assert client.get("/healthz").status_code == 200

    key_path = settings.secret_key_path
    assert key_path.exists()
    assert oct(key_path.stat().st_mode & 0o777) == "0o600"


def test_startup_accepts_existing_key_with_encrypted_credentials(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    settings.ensure_data_dir()
    key = b"k" * 32
    settings.secret_key_path.write_bytes(key)
    os.chmod(settings.secret_key_path, 0o600)
    _insert_encrypted_source(settings, SecretCipher(key).encrypt_json({"token": "live"}))

    with TestClient(create_app(settings)) as client:
        assert client.get("/healthz").status_code == 200
