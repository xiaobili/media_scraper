from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.adapters.db.engine import Database
from app.domain.models.operation import Operation

_COLUMNS = (
    "id, plan_id, plan_item_id, endpoint_id, seq, op_type, src_path, dst_path, "
    "size_bytes, mtime_ms, created_object, status, error_message, created_at_ms"
)


def _to_operation(row: RowMapping) -> Operation:
    return Operation(
        id=int(row["id"]),
        plan_id=int(row["plan_id"]),
        plan_item_id=int(row["plan_item_id"]),
        endpoint_id=int(row["endpoint_id"]),
        seq=int(row["seq"]),
        op_type=str(row["op_type"]),
        src_path=str(row["src_path"]) if row["src_path"] is not None else None,
        dst_path=str(row["dst_path"]) if row["dst_path"] is not None else None,
        size_bytes=int(row["size_bytes"]) if row["size_bytes"] is not None else None,
        mtime_ms=int(row["mtime_ms"]) if row["mtime_ms"] is not None else None,
        created_object=bool(row["created_object"]),
        status=str(row["status"]),
        error_message=(
            str(row["error_message"]) if row["error_message"] is not None else None
        ),
        created_at_ms=int(row["created_at_ms"]),
    )


class OperationRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def next_seq(self, plan_item_id: int) -> int:
        with self._db.read() as connection:
            value = connection.execute(
                text(
                    "SELECT COALESCE(MAX(seq), 0) + 1 FROM operations "
                    "WHERE plan_item_id = :plan_item_id"
                ),
                {"plan_item_id": plan_item_id},
            ).scalar_one()
        return int(value)

    def append(
        self,
        *,
        plan_id: int,
        plan_item_id: int,
        endpoint_id: int,
        seq: int,
        op_type: str,
        src_path: str | None,
        dst_path: str | None,
        size_bytes: int | None,
        mtime_ms: int | None,
        created_object: bool,
        status: str,
        error_message: str | None,
        now_ms: int,
    ) -> Operation:
        with self._db.write() as connection:
            row = (
                connection.execute(
                    text(
                        "INSERT INTO operations "
                        "(plan_id, plan_item_id, endpoint_id, seq, op_type, src_path, "
                        "dst_path, size_bytes, mtime_ms, created_object, status, "
                        "error_message, created_at_ms) "
                        "VALUES (:plan_id, :plan_item_id, :endpoint_id, :seq, :op_type, "
                        ":src_path, :dst_path, :size_bytes, :mtime_ms, :created_object, "
                        ":status, :error_message, :now_ms) "
                        f"RETURNING {_COLUMNS}"
                    ),
                    {
                        "plan_id": plan_id,
                        "plan_item_id": plan_item_id,
                        "endpoint_id": endpoint_id,
                        "seq": seq,
                        "op_type": op_type,
                        "src_path": src_path,
                        "dst_path": dst_path,
                        "size_bytes": size_bytes,
                        "mtime_ms": mtime_ms,
                        "created_object": int(created_object),
                        "status": status,
                        "error_message": error_message,
                        "now_ms": now_ms,
                    },
                )
                .mappings()
                .one()
            )
        return _to_operation(row)

    def list_by_plan(self, plan_id: int) -> list[Operation]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(
                        f"SELECT {_COLUMNS} FROM operations "
                        "WHERE plan_id = :plan_id ORDER BY plan_item_id, seq"
                    ),
                    {"plan_id": plan_id},
                )
                .mappings()
                .all()
            )
        return [_to_operation(row) for row in rows]

    def list_by_item(self, plan_item_id: int) -> list[Operation]:
        with self._db.read() as connection:
            rows = (
                connection.execute(
                    text(
                        f"SELECT {_COLUMNS} FROM operations "
                        "WHERE plan_item_id = :plan_item_id ORDER BY seq"
                    ),
                    {"plan_item_id": plan_item_id},
                )
                .mappings()
                .all()
            )
        return [_to_operation(row) for row in rows]
