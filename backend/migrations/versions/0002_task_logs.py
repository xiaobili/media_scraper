"""task logs

Revision ID: 0002_task_logs
Revises: 0001_initial_schema
Create Date: 2026-11-25 00:00:00.000000
"""

from __future__ import annotations

from alembic import op

revision = "0002_task_logs"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

_DDL = """\
CREATE TABLE task_logs (
    id            INTEGER PRIMARY KEY,
    task_id       INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    level         TEXT    NOT NULL CHECK (level IN ('info', 'warning', 'error')),
    message       TEXT    NOT NULL,
    detail_json   TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(detail_json)),
    created_at_ms INTEGER NOT NULL
) STRICT;

CREATE INDEX idx_task_logs_task ON task_logs(task_id, id);
"""


def _execute(statement: str) -> None:
    op.get_bind().exec_driver_sql(statement)


def upgrade() -> None:
    for statement in _DDL.split(";"):
        statement = statement.strip()
        if statement:
            _execute(statement)


def downgrade() -> None:
    _execute("DROP INDEX IF EXISTS idx_task_logs_task")
    _execute("DROP TABLE IF EXISTS task_logs")
