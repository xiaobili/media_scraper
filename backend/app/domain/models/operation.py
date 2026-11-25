from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Operation:
    id: int
    plan_id: int
    plan_item_id: int
    endpoint_id: int
    seq: int
    op_type: str
    src_path: str | None
    dst_path: str | None
    size_bytes: int | None
    mtime_ms: int | None
    created_object: bool
    status: str
    error_message: str | None
    created_at_ms: int
