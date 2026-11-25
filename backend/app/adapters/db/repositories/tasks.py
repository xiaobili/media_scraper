from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.adapters.db.engine import Database
from app.domain.models.task import Task

_COLUMNS = (
    "id, type, library_id, plan_id, retry_of_task_id, status, progress, "
    "counts_json, params_json, result_json, error_code, error_message, "
    "cancel_requested, lease_owner, lease_expires_at_ms, heartbeat_at_ms, "
    "started_at_ms, finished_at_ms, created_at_ms, updated_at_ms"
)


def _to_task(row: RowMapping) -> Task:
    return Task(
        id=int(row["id"]),
        type=str(row["type"]),
        library_id=int(row["library_id"]) if row["library_id"] is not None else None,
        plan_id=int(row["plan_id"]) if row["plan_id"] is not None else None,
        retry_of_task_id=(
            int(row["retry_of_task_id"]) if row["retry_of_task_id"] is not None else None
        ),
        status=str(row["status"]),
        progress=float(row["progress"]),
        counts={
            str(key): int(value)
            for key, value in json.loads(row["counts_json"]).items()
        },
        params=dict(json.loads(row["params_json"])),
        result=(
            dict(json.loads(row["result_json"]))
            if row["result_json"] is not None
            else None
        ),
        error_code=str(row["error_code"]) if row["error_code"] is not None else None,
        error_message=(
            str(row["error_message"]) if row["error_message"] is not None else None
        ),
        cancel_requested=bool(row["cancel_requested"]),
        lease_owner=str(row["lease_owner"]) if row["lease_owner"] is not None else None,
        lease_expires_at_ms=(
            int(row["lease_expires_at_ms"])
            if row["lease_expires_at_ms"] is not None
            else None
        ),
        heartbeat_at_ms=(
            int(row["heartbeat_at_ms"]) if row["heartbeat_at_ms"] is not None else None
        ),
        started_at_ms=(
            int(row["started_at_ms"]) if row["started_at_ms"] is not None else None
        ),
        finished_at_ms=(
            int(row["finished_at_ms"]) if row["finished_at_ms"] is not None else None
        ),
        created_at_ms=int(row["created_at_ms"]),
        updated_at_ms=int(row["updated_at_ms"]),
    )


class TaskRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def create(
        self,
        *,
        type: str,
        library_id: int | None,
        plan_id: int | None,
        params: dict[str, object],
        now_ms: int,
        retry_of_task_id: int | None = None,
    ) -> Task:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "INSERT INTO tasks "
                        "(type, library_id, plan_id, retry_of_task_id, status, "
                        "progress, counts_json, params_json, created_at_ms, updated_at_ms) "
                        "VALUES (:type, :library_id, :plan_id, :retry_of_task_id, "
                        "'pending', 0, '{}', :params_json, :now_ms, :now_ms) "
                        f"RETURNING {_COLUMNS}"
                    ),
                    {
                        "type": type,
                        "library_id": library_id,
                        "plan_id": plan_id,
                        "retry_of_task_id": retry_of_task_id,
                        "params_json": json.dumps(params, ensure_ascii=False),
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .one()
            )
        return _to_task(row)

    def get(self, task_id: int) -> Task | None:
        with self._db.read() as connection:
            row = (
                connection.execute(
                    text(f"SELECT {_COLUMNS} FROM tasks WHERE id = :task_id"),
                    {"task_id": task_id},
                )
                .mappings()
                .first()
            )
        return _to_task(row) if row is not None else None

    def claim(self, owner: str, now_ms: int, lease_ms: int = 60_000) -> Task | None:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "UPDATE tasks SET status = 'running', lease_owner = :owner, "
                        "lease_expires_at_ms = :expires, heartbeat_at_ms = :now_ms, "
                        "started_at_ms = COALESCE(started_at_ms, :now_ms), "
                        "updated_at_ms = :now_ms, row_version = row_version + 1 "
                        "WHERE id = ("
                        "  SELECT id FROM tasks WHERE status = 'pending' "
                        "  AND (lease_expires_at_ms IS NULL OR lease_expires_at_ms < :now_ms) "
                        "  ORDER BY created_at_ms LIMIT 1"
                        ") "
                        f"RETURNING {_COLUMNS}"
                    ),
                    {
                        "owner": owner,
                        "expires": now_ms + lease_ms,
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .first()
            )
        return _to_task(row) if row is not None else None

    def update_progress(
        self,
        task_id: int,
        *,
        progress: float,
        counts: dict[str, int],
        now_ms: int,
    ) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE tasks SET progress = :progress, counts_json = :counts_json, "
                    "heartbeat_at_ms = :now_ms, lease_expires_at_ms = :expires, "
                    "updated_at_ms = :now_ms WHERE id = :task_id"
                ),
                {
                    "task_id": task_id,
                    "progress": progress,
                    "counts_json": json.dumps(counts, ensure_ascii=False),
                    "now_ms": now_ms,
                    "expires": now_ms + 60_000,
                },
            )

    def finish(
        self,
        task_id: int,
        *,
        status: str,
        result: dict[str, object] | None,
        error_code: str | None,
        error_message: str | None,
        now_ms: int,
    ) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE tasks SET status = :status, result_json = :result_json, "
                    "error_code = :error_code, error_message = :error_message, "
                    "finished_at_ms = :now_ms, updated_at_ms = :now_ms, "
                    "lease_owner = NULL, lease_expires_at_ms = NULL, "
                    "row_version = row_version + 1 WHERE id = :task_id"
                ),
                {
                    "task_id": task_id,
                    "status": status,
                    "result_json": (
                        json.dumps(result, ensure_ascii=False)
                        if result is not None
                        else None
                    ),
                    "error_code": error_code,
                    "error_message": error_message,
                    "now_ms": now_ms,
                },
            )

    def cancel(self, task_id: int, now_ms: int) -> Task | None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE tasks SET cancel_requested = 1, updated_at_ms = :now_ms "
                    "WHERE id = :task_id "
                    "AND status IN ('pending', 'running')"
                ),
                {"task_id": task_id, "now_ms": now_ms},
            )
        return self.get(task_id)

    def is_cancelled(self, task_id: int) -> bool:
        with self._db.read() as connection:
            value = connection.execute(
                text("SELECT cancel_requested FROM tasks WHERE id = :task_id"),
                {"task_id": task_id},
            ).scalar_one_or_none()
        return bool(value)

    def recover_interrupted(self, now_ms: int) -> int:
        # Single-runner process: any task still marked running at startup is orphaned.
        with self._db.write() as connection:
            result = connection.execute(
                text(
                    "UPDATE tasks SET status = 'interrupted', lease_owner = NULL, "
                    "lease_expires_at_ms = NULL, updated_at_ms = :now_ms "
                    "WHERE status = 'running'"
                ),
                {"now_ms": now_ms},
            )
        return int(result.rowcount or 0)

    def heartbeat(self, task_id: int, now_ms: int) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "UPDATE tasks SET heartbeat_at_ms = :now_ms, "
                    "lease_expires_at_ms = :expires, updated_at_ms = :now_ms "
                    "WHERE id = :task_id AND status = 'running'"
                ),
                {
                    "task_id": task_id,
                    "now_ms": now_ms,
                    "expires": now_ms + 60_000,
                },
            )

    def list_page(
        self,
        *,
        status: str | None,
        type: str | None,
        library_id: int | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Task], int]:
        where = ["1 = 1"]
        params: dict[str, object] = {"limit": limit, "offset": offset}
        if status:
            where.append("status = :status")
            params["status"] = status
        if type:
            where.append("type = :type")
            params["type"] = type
        if library_id is not None:
            where.append("library_id = :library_id")
            params["library_id"] = library_id
        where_sql = " AND ".join(where)
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(
                        f"SELECT {_COLUMNS} FROM tasks WHERE {where_sql} "
                        "ORDER BY id DESC LIMIT :limit OFFSET :offset"
                    ),
                    params,
                )
                .mappings()
                .all()
            )
            total = connection.execute(
                text(f"SELECT count(*) FROM tasks WHERE {where_sql}"),
                params,
            ).scalar_one()
        return [_to_task(row) for row in rows], int(total)
