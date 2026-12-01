"""add strm mirror configuration and artifacts

Revision ID: 0005_strm_mirror
Revises: 0004_library_execution_settings
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0005_strm_mirror"
down_revision: str | None = "0004_library_execution_settings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ADD_COLUMNS = (
    "ALTER TABLE source_endpoints ADD COLUMN strm_base_url TEXT",
    "ALTER TABLE source_endpoints ADD COLUMN strm_url_template TEXT",
    "ALTER TABLE libraries ADD COLUMN strm_json TEXT NOT NULL DEFAULT '{}' "
    "CHECK (json_valid(strm_json))",
)

_STRM_ARTIFACTS_DDL = """\
CREATE TABLE strm_artifacts (
    id              INTEGER PRIMARY KEY,
    library_id      INTEGER NOT NULL REFERENCES libraries(id) ON DELETE CASCADE,
    endpoint_id     INTEGER NOT NULL REFERENCES source_endpoints(id) ON DELETE CASCADE,
    series_id       INTEGER REFERENCES series(id) ON DELETE SET NULL,
    kind            TEXT    NOT NULL CHECK (kind IN ('strm','episode_nfo','series_nfo',
                                                      'poster','fanart','season_poster','thumb')),
    source_path     TEXT,
    dst_path        TEXT    NOT NULL,
    dst_path_key    TEXT    NOT NULL,
    content_sha256  TEXT,
    content_text    TEXT,
    source_url      TEXT,
    size_bytes      INTEGER CHECK (size_bytes IS NULL OR size_bytes >= 0),
    mtime_ms        INTEGER,
    state           TEXT    NOT NULL DEFAULT 'active'
                            CHECK (state IN ('active','unregistered','deleted')),
    created_at_ms   INTEGER NOT NULL,
    updated_at_ms   INTEGER NOT NULL,
    UNIQUE (library_id, dst_path_key)
) STRICT;
CREATE INDEX idx_strm_artifacts_library_kind ON strm_artifacts(library_id, kind);
CREATE INDEX idx_strm_artifacts_source ON strm_artifacts(source_path);
"""

_PLANS_NEW_DDL = """\
CREATE TABLE plans_new (
    id                INTEGER PRIMARY KEY,
    library_id        INTEGER NOT NULL REFERENCES libraries(id) ON DELETE RESTRICT,
    kind              TEXT    NOT NULL DEFAULT 'apply' CHECK (kind IN ('apply', 'undo', 'strm')),
    mode              TEXT    NOT NULL CHECK (mode IN ('rename_in_place', 'archive', 'local_mirror', 'openlist_mirror')),
    status            TEXT    NOT NULL DEFAULT 'draft'
                              CHECK (status IN ('draft', 'confirmed', 'executing', 'completed',
                                                'partial', 'failed', 'canceled',
                                                'undoing', 'undone', 'partially_undone')),
    undo_of_plan_id   INTEGER REFERENCES plans_new(id) ON DELETE RESTRICT,
    summary_json      TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(summary_json)),
    created_at_ms     INTEGER NOT NULL,
    confirmed_at_ms   INTEGER,
    executed_at_ms    INTEGER,
    undone_at_ms      INTEGER,
    updated_at_ms     INTEGER NOT NULL,
    row_version       INTEGER NOT NULL DEFAULT 0,
    CHECK (kind <> 'undo' OR undo_of_plan_id IS NOT NULL),
    CHECK (undo_of_plan_id IS NULL OR undo_of_plan_id <> id)
) STRICT;
"""

_PLAN_ITEMS_NEW_DDL = """\
CREATE TABLE plan_items_new (
    id                   INTEGER PRIMARY KEY,
    plan_id              INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    media_file_id        INTEGER NOT NULL REFERENCES media_files(id) ON DELETE RESTRICT,
    action               TEXT    NOT NULL CHECK (action IN ('rename', 'archive', 'undo', 'strm')),
    src_path             TEXT,
    dst_path             TEXT,
    sidecar_json         TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(sidecar_json)),
    expected_size_bytes  INTEGER CHECK (expected_size_bytes IS NULL OR expected_size_bytes >= 0),
    expected_mtime_ms    INTEGER,
    status               TEXT    NOT NULL DEFAULT 'pending'
                                 CHECK (status IN ('pending', 'skipped', 'succeeded', 'failed', 'undone')),
    error_message        TEXT,
    created_at_ms        INTEGER NOT NULL,
    updated_at_ms        INTEGER NOT NULL,
    UNIQUE (plan_id, media_file_id)
) STRICT;
"""

_PLANS_OLD_DDL = """\
CREATE TABLE plans_old (
    id                INTEGER PRIMARY KEY,
    library_id        INTEGER NOT NULL REFERENCES libraries(id) ON DELETE RESTRICT,
    kind              TEXT    NOT NULL DEFAULT 'apply' CHECK (kind IN ('apply', 'undo')),
    mode              TEXT    NOT NULL CHECK (mode IN ('rename_in_place', 'archive')),
    status            TEXT    NOT NULL DEFAULT 'draft'
                              CHECK (status IN ('draft', 'confirmed', 'executing', 'completed',
                                                'partial', 'failed', 'canceled',
                                                'undoing', 'undone', 'partially_undone')),
    undo_of_plan_id   INTEGER REFERENCES plans_old(id) ON DELETE RESTRICT,
    summary_json      TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(summary_json)),
    created_at_ms     INTEGER NOT NULL,
    confirmed_at_ms   INTEGER,
    executed_at_ms    INTEGER,
    undone_at_ms      INTEGER,
    updated_at_ms     INTEGER NOT NULL,
    row_version       INTEGER NOT NULL DEFAULT 0,
    CHECK (kind <> 'undo' OR undo_of_plan_id IS NOT NULL),
    CHECK (undo_of_plan_id IS NULL OR undo_of_plan_id <> id)
) STRICT;
"""

_PLAN_ITEMS_OLD_DDL = """\
CREATE TABLE plan_items_old (
    id                   INTEGER PRIMARY KEY,
    plan_id              INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    media_file_id        INTEGER NOT NULL REFERENCES media_files(id) ON DELETE RESTRICT,
    action               TEXT    NOT NULL CHECK (action IN ('rename', 'archive', 'undo')),
    src_path             TEXT,
    dst_path             TEXT,
    sidecar_json         TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(sidecar_json)),
    expected_size_bytes  INTEGER CHECK (expected_size_bytes IS NULL OR expected_size_bytes >= 0),
    expected_mtime_ms    INTEGER,
    status               TEXT    NOT NULL DEFAULT 'pending'
                                 CHECK (status IN ('pending', 'skipped', 'succeeded', 'failed', 'undone')),
    error_message        TEXT,
    created_at_ms        INTEGER NOT NULL,
    updated_at_ms        INTEGER NOT NULL,
    UNIQUE (plan_id, media_file_id)
) STRICT;
"""

_PLANS_INDEXES = (
    "CREATE INDEX idx_plans_library_created ON plans(library_id, created_at_ms DESC)",
    "CREATE INDEX idx_plans_status ON plans(status, created_at_ms DESC)",
)

_PLAN_ITEMS_INDEXES = (
    "CREATE INDEX idx_plan_items_plan_status ON plan_items(plan_id, status)",
    "CREATE INDEX idx_plan_items_media ON plan_items(media_file_id)",
)


def _execute(statement: str) -> None:
    op.get_bind().exec_driver_sql(statement)


def _execute_all(statements: Sequence[str]) -> None:
    for statement in statements:
        _execute(statement)


def _split_ddl(ddl: str) -> list[str]:
    return [part.strip() for part in ddl.split(";") if part.strip()]


def upgrade() -> None:
    _execute_all(_ADD_COLUMNS)
    _execute_all(_split_ddl(_STRM_ARTIFACTS_DDL))

    _execute_all(_split_ddl(_PLANS_NEW_DDL))
    _execute("INSERT INTO plans_new SELECT * FROM plans")
    _execute("DROP TABLE plans")
    _execute("ALTER TABLE plans_new RENAME TO plans")
    _execute_all(_PLANS_INDEXES)

    _execute_all(_split_ddl(_PLAN_ITEMS_NEW_DDL))
    _execute("INSERT INTO plan_items_new SELECT * FROM plan_items")
    _execute("DROP TABLE plan_items")
    _execute("ALTER TABLE plan_items_new RENAME TO plan_items")
    _execute_all(_PLAN_ITEMS_INDEXES)


def downgrade() -> None:
    strm_plans = (
        "SELECT id FROM plans WHERE kind = 'strm' "
        "OR undo_of_plan_id IN (SELECT id FROM plans WHERE kind = 'strm')"
    )
    _execute(f"DELETE FROM operations WHERE plan_id IN ({strm_plans})")
    _execute(f"DELETE FROM plan_items WHERE plan_id IN ({strm_plans})")
    _execute(f"DELETE FROM plan_series_sidecars WHERE plan_id IN ({strm_plans})")
    _execute(f"DELETE FROM plans WHERE id IN ({strm_plans})")

    _execute("DROP INDEX IF EXISTS idx_strm_artifacts_source")
    _execute("DROP INDEX IF EXISTS idx_strm_artifacts_library_kind")
    _execute("DROP TABLE IF EXISTS strm_artifacts")

    _execute("ALTER TABLE source_endpoints DROP COLUMN strm_url_template")
    _execute("ALTER TABLE source_endpoints DROP COLUMN strm_base_url")
    _execute("ALTER TABLE libraries DROP COLUMN strm_json")

    _execute_all(_split_ddl(_PLANS_OLD_DDL))
    _execute("INSERT INTO plans_old SELECT * FROM plans")
    _execute("DROP TABLE plans")
    _execute("ALTER TABLE plans_old RENAME TO plans")
    _execute_all(_PLANS_INDEXES)

    _execute_all(_split_ddl(_PLAN_ITEMS_OLD_DDL))
    _execute("INSERT INTO plan_items_old SELECT * FROM plan_items")
    _execute("DROP TABLE plan_items")
    _execute("ALTER TABLE plan_items_old RENAME TO plan_items")
    _execute_all(_PLAN_ITEMS_INDEXES)
