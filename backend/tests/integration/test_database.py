from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError

from app.adapters.db.engine import Database
from app.config import Settings


def make_settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path)


def test_initialize_creates_all_tables(tmp_path: Path) -> None:
    db = Database(make_settings(tmp_path).resolved_database_url)
    db.initialize()

    assert db.check() is True
    with db.read() as conn:
        names = {
            row[0]
            for row in conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' AND name <> 'alembic_version'"
            )
        }
        revisions = conn.exec_driver_sql("SELECT version_num FROM alembic_version").fetchall()
        integrity = conn.exec_driver_sql("PRAGMA integrity_check").scalar_one()
        strict = conn.exec_driver_sql(
            "SELECT count(*) FROM pragma_table_list "
            "WHERE schema='main' AND type='table' AND name NOT LIKE 'sqlite_%' AND strict=1"
        ).scalar_one()

    assert "users" in names
    assert "media_files" in names
    assert "operations" in names
    assert "strm_artifacts" in names
    assert len(names) == 18
    assert len(revisions) == 1
    assert integrity == "ok"
    assert strict == 18
    db.close()


def test_foreign_keys_are_enforced(tmp_path: Path) -> None:
    db = Database(make_settings(tmp_path).resolved_database_url)
    db.initialize()

    with pytest.raises(IntegrityError), db.write() as conn:
        conn.exec_driver_sql(
            "INSERT INTO libraries "
            "(name, endpoint_id, root_path, root_path_key, media_type, "
            "created_at_ms, updated_at_ms) "
            "VALUES ('bad', 999, '/tv', '/tv', 'tv', 1, 1)"
        )

    db.close()


def test_schema_copy_matches_docs(tmp_path: Path) -> None:
    # The packaged schema is the runtime source; docs/db/schema.sql is the design artifact.
    packaged = Path(__file__).parents[2] / "app" / "adapters" / "db" / "schema.sql"
    documented = Path(__file__).parents[3] / "docs" / "db" / "schema.sql"
    assert packaged.read_text(encoding="utf-8") == documented.read_text(encoding="utf-8")
