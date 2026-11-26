from __future__ import annotations

MAX_EXECUTION_WORKERS = 16
MAX_OPENLIST_WORKERS = 4


def effective_execution_workers(concurrency: int, source_type: str) -> int:
    value = max(1, min(concurrency, MAX_EXECUTION_WORKERS))
    if source_type == "openlist":
        return min(value, MAX_OPENLIST_WORKERS)
    return value
