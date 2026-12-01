from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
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


def _normalize_sql(sql: str | None) -> str | None:
    return " ".join(sql.replace('"', "").split()) if sql else sql


def schema_objects(database: Path) -> list[tuple[str, str, str, str | None]]:
    """Return the full SQLite catalog, ignoring formatting-only differences."""
    connection = sqlite3.connect(database)
    try:
        rows = connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' AND name <> 'alembic_version' "
            "ORDER BY type, name"
        ).fetchall()
    finally:
        connection.close()
    return [
        (kind, name, table, _normalize_sql(sql))
        for kind, name, table, sql in rows
    ]


def test_migration_chain_matches_schema_sql(tmp_path: Path) -> None:
    """The executable schema.sql baseline and the migration chain must not drift."""
    schema_db = tmp_path / "schema.db"
    create_from_schema(schema_db)

    migrated_db = tmp_path / "migrated.db"
    command.upgrade(alembic_config(migrated_db), "head")

    baseline = schema_objects(schema_db)
    assert len(baseline) == 45  # 18 tables + 26 indexes + 1 view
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
    assert table_count == 19  # 18 application tables + alembic_version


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


def seed_legacy_plan(database: Path) -> None:
    connection = sqlite3.connect(database)
    try:
        connection.executescript(
            """
            INSERT INTO source_endpoints
                (id, name, type, base_path, capabilities_json, writable,
                 created_at_ms, updated_at_ms)
            VALUES (1, 'local', 'local', '/media', '{}', 1, 1, 1);
            INSERT INTO libraries
                (id, name, endpoint_id, root_path, root_path_key, media_type,
                 created_at_ms, updated_at_ms)
            VALUES (1, 'TV', 1, '/media/tv', '/media/tv', 'tv', 1, 1);
            INSERT INTO series
                (id, library_id, folder_path, folder_path_key, parsed_title,
                 parsed_title_key, media_type, title, created_at_ms, updated_at_ms)
            VALUES (1, 1, '/media/tv/Show', '/media/tv/show', 'Show', 'show',
                    'tv', 'Show', 1, 1);
            INSERT INTO media_files
                (id, library_id, endpoint_id, series_id, path, path_key, parent_path,
                 name, ext, size_bytes, mtime_ms, parse_state, created_at_ms, updated_at_ms)
            VALUES (1, 1, 1, 1, '/media/tv/Show/Show.S01E01.mkv',
                    '/media/tv/show/show.s01e01.mkv', '/media/tv/Show',
                    'Show.S01E01.mkv', '.mkv', 1, 1, 'parsed', 1, 1);
            INSERT INTO plans
                (id, library_id, mode, status, summary_json, created_at_ms, updated_at_ms)
            VALUES (1, 1, 'archive', 'completed', '{}', 10, 10);
            INSERT INTO plan_items
                (id, plan_id, media_file_id, action, src_path, dst_path, sidecar_json,
                 status, created_at_ms, updated_at_ms)
            VALUES (1, 1, 1, 'archive', '/media/tv/Show/Show.S01E01.mkv',
                    '/media/tv/Show/Season 01/Show - S01E01.mkv',
                    '{"series_nfo":{"dst":"/media/tv/Show/tvshow.nfo"},"images":[{"kind":"poster","url":"https://img/p.jpg","dst":"/media/tv/Show/poster.jpg"}]}',
                    'succeeded', 10, 10);
            INSERT INTO operations
                (plan_id, plan_item_id, endpoint_id, seq, op_type, dst_path,
                 created_object, status, created_at_ms)
            VALUES (1, 1, 1, 1, 'upload', '/media/tv/Show/tvshow.nfo', 1, 'succeeded', 11);
            """
        )
        connection.commit()
    finally:
        connection.close()


def test_0003_backfills_series_sidecars_from_item_json(tmp_path: Path) -> None:
    database = tmp_path / "migrated.db"
    config = alembic_config(database)
    command.upgrade(config, "0002_task_logs")
    seed_legacy_plan(database)
    command.upgrade(config, "head")

    connection = sqlite3.connect(database)
    try:
        rows = connection.execute(
            "SELECT kind, dst_path, url, season, status FROM plan_series_sidecars "
            "WHERE plan_id = 1 ORDER BY kind"
        ).fetchall()
    finally:
        connection.close()

    assert rows == [
        ("poster", "/media/tv/Show/poster.jpg", "https://img/p.jpg", None, "skipped"),
        ("series_nfo", "/media/tv/Show/tvshow.nfo", None, None, "succeeded"),
    ]


def test_0004_adds_library_execution_settings_with_defaults(tmp_path: Path) -> None:
    database = tmp_path / "migrated.db"
    config = alembic_config(database)
    command.upgrade(config, "0003_plan_series_sidecars")
    seed_legacy_plan(database)
    command.upgrade(config, "head")

    connection = sqlite3.connect(database)
    try:
        row = connection.execute(
            "SELECT execution_concurrency, write_options_json "
            "FROM libraries WHERE id = 1"
        ).fetchone()
    finally:
        connection.close()

    assert row == (4, "{}")


def test_0005_adds_strm_schema_with_defaults(tmp_path: Path) -> None:
    database = tmp_path / "migrated.db"
    config = alembic_config(database)
    command.upgrade(config, "0004_library_execution_settings")

    connection = sqlite3.connect(database)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(source_endpoints)")}
        assert "strm_base_url" not in columns
        assert "strm_url_template" not in columns
    finally:
        connection.close()

    seed_legacy_plan(database)
    command.upgrade(config, "head")

    connection = sqlite3.connect(database)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(source_endpoints)")}
        assert {"strm_base_url", "strm_url_template"} <= columns
        library_columns = {row[1] for row in connection.execute("PRAGMA table_info(libraries)")}
        assert "strm_json" in library_columns
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='strm_artifacts'"
        ).fetchone()
        assert connection.execute(
            "SELECT id, kind, mode, status FROM plans"
        ).fetchall() == [(1, "apply", "archive", "completed")]
        assert connection.execute(
            "SELECT id, action FROM plan_items"
        ).fetchall() == [(1, "archive")]
        connection.execute(
            "INSERT INTO plans "
            "(library_id, kind, mode, status, summary_json, created_at_ms, updated_at_ms) "
            "VALUES (1, 'strm', 'local_mirror', 'draft', '{}', 1, 1)"
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO plans "
                "(library_id, kind, mode, status, summary_json, created_at_ms, updated_at_ms) "
                "VALUES (1, 'apply', 'not_a_mode', 'draft', '{}', 1, 1)"
            )
        connection.execute(
            "INSERT INTO plan_items "
            "(plan_id, media_file_id, action, status, created_at_ms, updated_at_ms) "
            "VALUES (2, 1, 'strm', 'pending', 1, 1)"
        )
    finally:
        connection.close()
