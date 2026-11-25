from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.adapters.db.engine import Database
from app.domain.models.task_log import TaskLog

_COLUMNS = "id, task_id, level, message, detail_json, created_at_ms"


def _to_task_log(row: RowMapping) -> TaskLog:
    return TaskLog(
        id=int(row["id"]),
        task_id=int(row["task_id"]),
        level=str(row["level"]),
        message=str(row["message"]),
        detail=dict(json.loads(row["detail_json"])),
        created_at_ms=int(row["created_at_ms"]),
    )


class TaskLogRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def append(
        self,
        *,
        task_id: int,
        level: str,
        message: str,
        detail: dict[str, object] | None,
        now_ms: int,
    ) -> TaskLog:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "INSERT INTO task_logs "
                        "(task_id, level, message, detail_json, created_at_ms) "
                        "VALUES (:task_id, :level, :message, :detail_json, :now_ms) "
                        f"RETURNING {_COLUMNS}"
                    ),
                    {
                        "task_id": task_id,
                        "level": level,
                        "message": message,
                        "detail_json": json.dumps(
                            detail or {}, ensure_ascii=False
                        ),
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .one()
            )
        return _to_task_log(row)

    def list(
        self,
        task_id: int,
        *,
        after_id: int = 0,
        limit: int = 200,
    ) -> list[TaskLog]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(
                        f"SELECT {_COLUMNS} FROM task_logs "
                        "WHERE task_id = :task_id AND id > :after_id "
                        "ORDER BY id LIMIT :limit"
                    ),
                    {
                        "task_id": task_id,
                        "after_id": after_id,
                        "limit": limit,
                    },
                )
                .mappings()
                .all()
            )
        return [_to_task_log(row) for row in rows]
