from __future__ import annotations

import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.adapters.db.engine import Database
from app.config import Settings

BACKEND_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = BACKEND_ROOT / "app" / "adapters" / "db" / "schema.sql"


def alembic_config(database: Path) -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", f"sqlite+pysqlite:///{database}")
    config.attributes["configure_logger"] = False
    return config


def create_from_schema(database: Path) -> None:
    connection = sqlite3.connect(database)
    try:
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        connection.commit()
    finally:
        connection.close()


def schema_objects(database: Path) -> list[tuple[str, str, str, str | None]]:
    """Return the full SQLite catalog, ignoring Alembic's bookkeeping table."""
    connection = sqlite3.connect(database)
    try:
        return connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' AND name <> 'alembic_version' "
            "ORDER BY type, name"
        ).fetchall()
    finally:
        connection.close()


def test_migration_chain_matches_schema_sql(tmp_path: Path) -> None:
    """The executable schema.sql baseline and the migration chain must not drift."""
    schema_db = tmp_path / "schema.db"
    create_from_schema(schema_db)

    migrated_db = tmp_path / "migrated.db"
    command.upgrade(alembic_config(migrated_db), "head")

    baseline = schema_objects(schema_db)
    assert len(baseline) == 38  # 15 tables + 22 indexes + 1 view
    assert schema_objects(migrated_db) == baseline


def test_upgrade_head_records_current_revision(tmp_path: Path) -> None:
    database = tmp_path / "migrated.db"
    config = alembic_config(database)
    command.upgrade(config, "head")

    expected = ScriptDirectory.from_config(config).get_current_head()
    connection = sqlite3.connect(database)
    try:
        rows = connection.execute("SELECT version_num FROM alembic_version").fetchall()
    finally:
        connection.close()

    assert rows == [(expected,)]


def test_initialize_applies_migration_chain(tmp_path: Path) -> None:
    database = Database(Settings(data_dir=tmp_path).resolved_database_url)
    database.initialize()

    expected = ScriptDirectory.from_config(
        alembic_config(tmp_path / "unused.db")
    ).get_current_head()
    with database.read() as connection:
        version = connection.exec_driver_sql(
            "SELECT version_num FROM alembic_version"
        ).scalar_one()
        table_count = connection.exec_driver_sql(
            "SELECT count(*) FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).scalar_one()
    database.close()

    assert version == expected
    assert table_count == 16  # 15 application tables + alembic_version


def test_initialize_stamps_legacy_schema_database(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    settings.ensure_data_dir()
    legacy_db = tmp_path / "media_scraper.db"
    create_from_schema(legacy_db)
    connection = sqlite3.connect(legacy_db)
    try:
        connection.execute(
            "INSERT INTO settings (key, value_json, encrypted, updated_at_ms) "
            "VALUES ('keep', '{}', 0, 1)"
        )
        connection.commit()
    finally:
        connection.close()

    database = Database(settings.resolved_database_url)
    database.initialize()
    database.initialize()  # second start must be a no-op

    expected = ScriptDirectory.from_config(
        alembic_config(tmp_path / "unused.db")
    ).get_current_head()
    with database.read() as connection:
        version = connection.exec_driver_sql(
            "SELECT version_num FROM alembic_version"
        ).scalar_one()
        kept = connection.exec_driver_sql(
            "SELECT value_json FROM settings WHERE key='keep'"
        ).scalar_one()
    database.close()

    assert version == expected
    assert kept == "{}"
