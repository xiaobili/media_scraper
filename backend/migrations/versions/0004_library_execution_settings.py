"""library execution settings

Revision ID: 0004_library_execution_settings
Revises: 0003_plan_series_sidecars
Create Date: 2026-11-27 00:00:00.000000
"""

from __future__ import annotations

from alembic import op

revision = "0004_library_execution_settings"
down_revision = "0003_plan_series_sidecars"
branch_labels = None
depends_on = None

_UPGRADE = (
    "ALTER TABLE libraries ADD COLUMN execution_concurrency INTEGER NOT NULL "
    "DEFAULT 4 CHECK (execution_concurrency BETWEEN 1 AND 16)",
    "ALTER TABLE libraries ADD COLUMN write_options_json TEXT NOT NULL "
    "DEFAULT '{}' CHECK (json_valid(write_options_json))",
)

_DOWNGRADE = (
    "ALTER TABLE libraries DROP COLUMN write_options_json",
    "ALTER TABLE libraries DROP COLUMN execution_concurrency",
)


def upgrade() -> None:
    for statement in _UPGRADE:
        op.get_bind().exec_driver_sql(statement)


def downgrade() -> None:
    for statement in _DOWNGRADE:
        op.get_bind().exec_driver_sql(statement)
