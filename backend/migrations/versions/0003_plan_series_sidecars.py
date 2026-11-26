"""plan series sidecars

Revision ID: 0003_plan_series_sidecars
Revises: 0002_task_logs
Create Date: 2026-11-26 00:00:00.000000
"""

from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

from alembic import op

revision = "0003_plan_series_sidecars"
down_revision = "0002_task_logs"
branch_labels = None
depends_on = None

_SEASON_RE = re.compile(r"season(\d+)-poster\.jpg$", re.IGNORECASE)
_EXECUTED_PLAN_STATUSES = {"completed", "partial", "undone", "partially_undone"}
_SERIES_IMAGE_KINDS = {"poster", "fanart", "season_poster"}

_DDL = """\
CREATE TABLE plan_series_sidecars (
    id             INTEGER PRIMARY KEY,
    plan_id        INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    series_id      INTEGER NOT NULL REFERENCES series(id) ON DELETE RESTRICT,
    series_title   TEXT    NOT NULL,
    folder_path    TEXT    NOT NULL,
    kind           TEXT    NOT NULL CHECK (kind IN ('series_nfo', 'poster', 'fanart', 'season_poster')),
    dst_path       TEXT    NOT NULL,
    url            TEXT,
    season         INTEGER CHECK (season IS NULL OR season >= 0),
    status         TEXT    NOT NULL DEFAULT 'pending'
                           CHECK (status IN ('pending', 'succeeded', 'skipped', 'failed')),
    error_message  TEXT,
    created_at_ms  INTEGER NOT NULL,
    updated_at_ms  INTEGER NOT NULL,
    UNIQUE (plan_id, dst_path)
) STRICT;

CREATE INDEX idx_plan_series_sidecars_plan ON plan_series_sidecars(plan_id, id);
"""


def _execute(statement: str) -> None:
    op.get_bind().exec_driver_sql(statement)


def upgrade() -> None:
    for statement in _DDL.split(";"):
        statement = statement.strip()
        if statement:
            _execute(statement)
    _backfill(op.get_bind())


def downgrade() -> None:
    _execute("DROP INDEX IF EXISTS idx_plan_series_sidecars_plan")
    _execute("DROP TABLE IF EXISTS plan_series_sidecars")


def _backfill(connection) -> None:
    rows = (
        connection.exec_driver_sql(
            "SELECT pi.plan_id, pi.sidecar_json, mf.series_id, "
            "COALESCE(s.title, s.parsed_title) AS series_title, "
            "p.status AS plan_status, p.created_at_ms "
            "FROM plan_items pi "
            "JOIN media_files mf ON mf.id = pi.media_file_id "
            "JOIN series s ON s.id = mf.series_id "
            "JOIN plans p ON p.id = pi.plan_id "
            "ORDER BY pi.plan_id, pi.id"
        )
        .mappings()
        .all()
    )
    seen: set[tuple[int, str]] = set()
    for row in rows:
        try:
            sidecars = json.loads(row["sidecar_json"] or "{}")
        except ValueError:
            continue
        if not isinstance(sidecars, dict):
            continue
        for kind, dst, url, season in _legacy_series_files(sidecars):
            key = (int(row["plan_id"]), dst)
            if key in seen:
                continue
            seen.add(key)
            status = _backfill_status(
                connection, int(row["plan_id"]), dst, str(row["plan_status"])
            )
            connection.exec_driver_sql(
                "INSERT INTO plan_series_sidecars "
                "(plan_id, series_id, series_title, folder_path, kind, dst_path, url, season, "
                "status, error_message, created_at_ms, updated_at_ms) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)",
                (
                    int(row["plan_id"]),
                    int(row["series_id"]),
                    str(row["series_title"]),
                    str(PurePosixPath(dst).parent),
                    kind,
                    dst,
                    url,
                    season,
                    status,
                    int(row["created_at_ms"]),
                    int(row["created_at_ms"]),
                ),
            )


def _legacy_series_files(
    sidecars: dict[str, object],
) -> list[tuple[str, str, str | None, int | None]]:
    files: list[tuple[str, str, str | None, int | None]] = []
    series_nfo = sidecars.get("series_nfo")
    if isinstance(series_nfo, dict) and isinstance(series_nfo.get("dst"), str):
        files.append(("series_nfo", series_nfo["dst"], None, None))
    images = sidecars.get("images")
    if isinstance(images, list):
        for image in images:
            if not isinstance(image, dict):
                continue
            kind = image.get("kind")
            dst = image.get("dst")
            url = image.get("url")
            if kind not in _SERIES_IMAGE_KINDS or not isinstance(dst, str):
                continue
            if not isinstance(url, str):
                continue
            match = _SEASON_RE.search(dst)
            season = int(match.group(1)) if kind == "season_poster" and match else None
            files.append((kind, dst, url, season))
    return files


def _backfill_status(connection, plan_id: int, dst: str, plan_status: str) -> str:
    succeeded = connection.exec_driver_sql(
        "SELECT 1 FROM operations WHERE plan_id = ? AND dst_path = ? "
        "AND op_type = 'upload' AND status = 'succeeded' LIMIT 1",
        (plan_id, dst),
    ).first()
    if succeeded is not None:
        return "succeeded"
    if plan_status in _EXECUTED_PLAN_STATUSES:
        return "skipped"
    return "pending"
