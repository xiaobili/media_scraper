from __future__ import annotations

import json
from collections.abc import Sequence

from sqlalchemy import bindparam, text
from sqlalchemy.engine import RowMapping

from app.adapters.db.engine import Database
from app.domain.models.plan import (
    NewPlanItem,
    NewSeriesSidecar,
    Plan,
    PlanItem,
    SeriesSidecar,
)

_PLAN_COLUMNS = (
    "id, library_id, kind, mode, status, undo_of_plan_id, summary_json, "
    "created_at_ms, confirmed_at_ms, executed_at_ms, undone_at_ms, updated_at_ms"
)
_ITEM_COLUMNS = (
    "id, plan_id, media_file_id, action, src_path, dst_path, sidecar_json, "
    "expected_size_bytes, expected_mtime_ms, status, error_message, "
    "created_at_ms, updated_at_ms"
)
_ITEM_COLUMNS_QUALIFIED = (
    "pi.id, pi.plan_id, pi.media_file_id, pi.action, pi.src_path, pi.dst_path, "
    "pi.sidecar_json, pi.expected_size_bytes, pi.expected_mtime_ms, pi.status, "
    "pi.error_message, pi.created_at_ms, pi.updated_at_ms"
)
_SERIES_SIDECAR_COLUMNS = (
    "id, plan_id, series_id, series_title, folder_path, kind, dst_path, url, "
    "season, status, error_message, created_at_ms, updated_at_ms"
)


def _optional_int(row: RowMapping, key: str) -> int | None:
    if key not in row:
        return None
    value = row[key]
    return int(value) if value is not None else None


def _optional_text(row: RowMapping, key: str) -> str | None:
    if key not in row:
        return None
    value = row[key]
    return str(value) if value is not None else None


def _normalize_sidecars(raw: dict[str, object]) -> dict[str, object]:
    """Keep only item-level artifacts; legacy series artifacts live in their own table."""
    sidecars: dict[str, object] = {}
    episode_nfo = raw.get("episode_nfo")
    if isinstance(episode_nfo, dict):
        sidecars["episode_nfo"] = episode_nfo
    images = raw.get("images")
    kept = (
        [
            image
            for image in images
            if isinstance(image, dict) and image.get("kind") == "thumb"
        ]
        if isinstance(images, list)
        else []
    )
    if kept:
        sidecars["images"] = kept
    for key, value in raw.items():
        if key not in {"episode_nfo", "series_nfo", "images"}:
            sidecars[key] = value
    return sidecars


def _to_item(row: RowMapping) -> PlanItem:    return PlanItem(
        id=int(row["id"]),
        plan_id=int(row["plan_id"]),
        media_file_id=int(row["media_file_id"]),
        action=str(row["action"]),
        src_path=str(row["src_path"]) if row["src_path"] is not None else None,
        dst_path=str(row["dst_path"]) if row["dst_path"] is not None else None,
        sidecars=_normalize_sidecars(dict(json.loads(row["sidecar_json"]))),
        expected_size_bytes=(
            int(row["expected_size_bytes"])
            if row["expected_size_bytes"] is not None
            else None
        ),
        expected_mtime_ms=(
            int(row["expected_mtime_ms"])
            if row["expected_mtime_ms"] is not None
            else None
        ),
        status=str(row["status"]),
        error_message=(
            str(row["error_message"]) if row["error_message"] is not None else None
        ),
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
        series_id=_optional_int(row, "series_id"),
        series_title=_optional_text(row, "series_title"),
    )


def _to_series_sidecar(row: RowMapping) -> SeriesSidecar:
    return SeriesSidecar(
        id=int(row["id"]),
        plan_id=int(row["plan_id"]),
        series_id=int(row["series_id"]),
        series_title=str(row["series_title"]),
        folder_path=str(row["folder_path"]),
        kind=str(row["kind"]),
        dst=str(row["dst_path"]),
        url=str(row["url"]) if row["url"] is not None else None,
        season=int(row["season"]) if row["season"] is not None else None,
        status=str(row["status"]),
        error_message=(
            str(row["error_message"]) if row["error_message"] is not None else None
        ),
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
    )


class PlanRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def create(
        self,
        *,
        library_id: int,
        kind: str,
        mode: str,
        undo_of_plan_id: int | None,
        summary: dict[str, object],
        items: Sequence[NewPlanItem],
        series_sidecars: Sequence[NewSeriesSidecar] = (),
        now_ms: int,
    ) -> Plan:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "INSERT INTO plans "
                        "(library_id, kind, mode, status, undo_of_plan_id, summary_json, "
                        "created_at_ms, updated_at_ms) "
                        "VALUES (:library_id, :kind, :mode, 'draft', :undo_of_plan_id, "
                        ":summary_json, :now_ms, :now_ms) "
                        f"RETURNING {_PLAN_COLUMNS}"
                    ),
                    {
                        "library_id": library_id,
                        "kind": kind,
                        "mode": mode,
                        "undo_of_plan_id": undo_of_plan_id,
                        "summary_json": json.dumps(summary, ensure_ascii=False),
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .one()
            )
            plan_id = int(row["id"])
            for item in items:
                connection.execute(
                    text(
                        "INSERT INTO plan_items "
                        "(plan_id, media_file_id, action, src_path, dst_path, "
                        "sidecar_json, expected_size_bytes, expected_mtime_ms, "
                        "status, created_at_ms, updated_at_ms) "
                        "VALUES (:plan_id, :media_file_id, :action, :src_path, "
                        ":dst_path, :sidecar_json, :expected_size_bytes, "
                        ":expected_mtime_ms, 'pending', :now_ms, :now_ms)"
                    ),
                    {
                        "plan_id": plan_id,
                        "media_file_id": item.media_file_id,
                        "action": item.action,
                        "src_path": item.src_path,
                        "dst_path": item.dst_path,
                        "sidecar_json": json.dumps(item.sidecars, ensure_ascii=False),
                        "expected_size_bytes": item.expected_size_bytes,
                        "expected_mtime_ms": item.expected_mtime_ms,
                        "now_ms": now_ms,
                    },
                )
            rows = (
                connection.execute(
                    text(f"SELECT {_ITEM_COLUMNS} FROM plan_items WHERE plan_id = :plan_id"),
                    {"plan_id": plan_id},
                )
                .mappings()
                .all()
            )
            for sidecar in series_sidecars:
                connection.execute(
                    text(
                        "INSERT INTO plan_series_sidecars "
                        "(plan_id, series_id, series_title, folder_path, kind, dst_path, "
                        "url, season, status, error_message, created_at_ms, updated_at_ms) "
                        "VALUES (:plan_id, :series_id, :series_title, :folder_path, :kind, "
                        ":dst_path, :url, :season, 'pending', NULL, :now_ms, :now_ms)"
                    ),
                    {
                        "plan_id": plan_id,
                        "series_id": sidecar.series_id,
                        "series_title": sidecar.series_title,
                        "folder_path": sidecar.folder_path,
                        "kind": sidecar.kind,
                        "dst_path": sidecar.dst,
                        "url": sidecar.url,
                        "season": sidecar.season,
                        "now_ms": now_ms,
                    },
                )
            series_rows = (
                connection.execute(
                    text(
                        f"SELECT {_SERIES_SIDECAR_COLUMNS} FROM plan_series_sidecars "
                        "WHERE plan_id = :plan_id ORDER BY id"
                    ),
                    {"plan_id": plan_id},
                )
                .mappings()
                .all()
            )
        items_out = tuple(_to_item(item) for item in rows)
        return Plan(
            id=plan_id,
            library_id=int(row["library_id"]),
            kind=str(row["kind"]),
            mode=str(row["mode"]),
            status=str(row["status"]),
            undo_of_plan_id=(
                int(row["undo_of_plan_id"]) if row["undo_of_plan_id"] is not None else None
            ),
            summary=dict(json.loads(row["summary_json"])),
            created_at_ms=int(row["created_at_ms"]),
            confirmed_at_ms=None,
            executed_at_ms=None,
            undone_at_ms=None,
            updated_at_ms=int(row["updated_at_ms"]),
            items=items_out,
            series_sidecars=tuple(_to_series_sidecar(item) for item in series_rows),
        )

    def get(self, plan_id: int) -> Plan | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(f"SELECT {_PLAN_COLUMNS} FROM plans WHERE id = :plan_id"),
                    {"plan_id": plan_id},
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            items = (
                connection.execute(
                    text(
                        f"SELECT {_ITEM_COLUMNS_QUALIFIED}, "
                        "mf.series_id AS series_id, "
                        "COALESCE(s.title, s.parsed_title) AS series_title "
                        "FROM plan_items pi "
                        "LEFT JOIN media_files mf ON mf.id = pi.media_file_id "
                        "LEFT JOIN series s ON s.id = mf.series_id "
                        "WHERE pi.plan_id = :plan_id ORDER BY pi.id"
                    ),
                    {"plan_id": plan_id},
                )
                .mappings()
                .all()
            )
            series_sidecars = (
                connection.execute(
                    text(
                        f"SELECT {_SERIES_SIDECAR_COLUMNS} FROM plan_series_sidecars "
                        "WHERE plan_id = :plan_id ORDER BY id"
                    ),
                    {"plan_id": plan_id},
                )
                .mappings()
                .all()
            )
        return _to_plan(row, items, series_sidecars)

    def list_by_library(self, library_id: int) -> list[Plan]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(
                        f"SELECT {_PLAN_COLUMNS} FROM plans "
                        "WHERE library_id = :library_id ORDER BY id DESC"
                    ),
                    {"library_id": library_id},
                )
                .mappings()
                .all()
            )
        return [_to_plan(row, []) for row in rows]

    def list_page(
        self,
        *,
        library_id: int | None,
        status: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Plan], int]:
        where = ["1 = 1"]
        params: dict[str, object] = {"limit": limit, "offset": offset}
        if library_id is not None:
            where.append("library_id = :library_id")
            params["library_id"] = library_id
        if status is not None:
            where.append("status = :status")
            params["status"] = status
        where_sql = " AND ".join(where)
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(
                        f"SELECT {_PLAN_COLUMNS} FROM plans WHERE {where_sql} "
                        "ORDER BY id DESC LIMIT :limit OFFSET :offset"
                    ),
                    params,
                )
                .mappings()
                .all()
            )
            total = connection.execute(
                text(f"SELECT count(*) FROM plans WHERE {where_sql}"),
                params,
            ).scalar_one()
        return [_to_plan(row, []) for row in rows], int(total)

    def update_status(
        self,
        plan_id: int,
        status: str,
        now_ms: int,
        *,
        confirmed: bool = False,
        executed: bool = False,
        undone: bool = False,
    ) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE plans SET status = :status, "
                    "confirmed_at_ms = CASE WHEN :confirmed = 1 THEN :now_ms "
                    "ELSE confirmed_at_ms END, "
                    "executed_at_ms = CASE WHEN :executed = 1 THEN :now_ms "
                    "ELSE executed_at_ms END, "
                    "undone_at_ms = CASE WHEN :undone = 1 THEN :now_ms "
                    "ELSE undone_at_ms END, "
                    "updated_at_ms = :now_ms, row_version = row_version + 1 "
                    "WHERE id = :plan_id"
                ),
                {
                    "plan_id": plan_id,
                    "status": status,
                    "now_ms": now_ms,
                    "confirmed": int(confirmed),
                    "executed": int(executed),
                    "undone": int(undone),
                },
            )

    def transition_status(
        self,
        plan_id: int,
        from_statuses: list[str],
        to_status: str,
        now_ms: int,
        *,
        confirmed: bool = False,
        executed: bool = False,
        undone: bool = False,
    ) -> bool:
        statement = text(
            "UPDATE plans SET status = :to_status, "
            "confirmed_at_ms = CASE WHEN :confirmed = 1 THEN :now_ms "
            "ELSE confirmed_at_ms END, "
            "executed_at_ms = CASE WHEN :executed = 1 THEN :now_ms "
            "ELSE executed_at_ms END, "
            "undone_at_ms = CASE WHEN :undone = 1 THEN :now_ms "
            "ELSE undone_at_ms END, "
            "updated_at_ms = :now_ms, row_version = row_version + 1 "
            "WHERE id = :plan_id AND status IN :from_statuses RETURNING id"
        ).bindparams(bindparam("from_statuses", expanding=True))
        with self._db.write() as connection:
            row = connection.execute(
                statement,
                {
                    "plan_id": plan_id,
                    "to_status": to_status,
                    "from_statuses": from_statuses,
                    "now_ms": now_ms,
                    "confirmed": int(confirmed),
                    "executed": int(executed),
                    "undone": int(undone),
                },
            ).first()
        return row is not None

    def recover_executing(self, now_ms: int) -> int:
        with self._db.write() as connection:
            result = connection.execute(
                text(
                    "UPDATE plans SET "
                    "status = CASE WHEN EXISTS ("
                    "  SELECT 1 FROM plan_items "
                    "  WHERE plan_id = plans.id AND status = 'succeeded'"
                    ") THEN 'partial' ELSE 'failed' END, "
                    "updated_at_ms = :now_ms, row_version = row_version + 1 "
                    "WHERE status = 'executing'"
                ),
                {"now_ms": now_ms},
            )
        return int(result.rowcount or 0)

    def update_item_status(
        self,
        item_id: int,
        status: str,
        error_message: str | None,
        now_ms: int,
    ) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE plan_items SET status = :status, "
                    "error_message = :error_message, updated_at_ms = :now_ms "
                    "WHERE id = :item_id"
                ),
                {
                    "item_id": item_id,
                    "status": status,
                    "error_message": error_message,
                    "now_ms": now_ms,
                },
            )

    def update_item_sidecars(
        self, item_id: int, sidecars: dict[str, object], now_ms: int
    ) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE plan_items SET sidecar_json = :sidecar_json, "
                    "updated_at_ms = :now_ms WHERE id = :item_id"
                ),
                {
                    "item_id": item_id,
                    "sidecar_json": json.dumps(sidecars, ensure_ascii=False),
                    "now_ms": now_ms,
                },
            )

    def update_series_sidecar_status(
        self,
        sidecar_id: int,
        status: str,
        error_message: str | None,
        now_ms: int,
    ) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE plan_series_sidecars SET status = :status, "
                    "error_message = :error_message, updated_at_ms = :now_ms "
                    "WHERE id = :sidecar_id"
                ),
                {
                    "sidecar_id": sidecar_id,
                    "status": status,
                    "error_message": error_message,
                    "now_ms": now_ms,
                },
            )


def _to_plan(
    row: RowMapping,
    items: Sequence[RowMapping],
    series_sidecars: Sequence[RowMapping] = (),
) -> Plan:
    return Plan(
        id=int(row["id"]),
        library_id=int(row["library_id"]),
        kind=str(row["kind"]),
        mode=str(row["mode"]),
        status=str(row["status"]),
        undo_of_plan_id=(
            int(row["undo_of_plan_id"]) if row["undo_of_plan_id"] is not None else None
        ),
        summary=dict(json.loads(row["summary_json"])),
        created_at_ms=int(row["created_at_ms"]),
        confirmed_at_ms=(
            int(row["confirmed_at_ms"]) if row["confirmed_at_ms"] is not None else None
        ),
        executed_at_ms=(
            int(row["executed_at_ms"]) if row["executed_at_ms"] is not None else None
        ),
        undone_at_ms=(
            int(row["undone_at_ms"]) if row["undone_at_ms"] is not None else None
        ),
        updated_at_ms=int(row["updated_at_ms"]),
        items=tuple(_to_item(item) for item in items),
        series_sidecars=tuple(_to_series_sidecar(item) for item in series_sidecars),
    )
