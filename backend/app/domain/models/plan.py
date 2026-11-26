from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NewPlanItem:
    media_file_id: int
    action: str
    src_path: str
    dst_path: str
    sidecars: dict[str, object]
    expected_size_bytes: int | None
    expected_mtime_ms: int | None


@dataclass(frozen=True, slots=True)
class PlanItem:
    id: int
    plan_id: int
    media_file_id: int
    action: str
    src_path: str | None
    dst_path: str | None
    sidecars: dict[str, object]
    expected_size_bytes: int | None
    expected_mtime_ms: int | None
    status: str
    error_message: str | None
    created_at_ms: int
    updated_at_ms: int
    series_id: int | None = None
    series_title: str | None = None


@dataclass(frozen=True, slots=True)
class NewSeriesSidecar:
    series_id: int
    series_title: str
    folder_path: str
    kind: str
    dst: str
    url: str | None = None
    season: int | None = None


@dataclass(frozen=True, slots=True)
class SeriesSidecar:
    id: int
    plan_id: int
    series_id: int
    series_title: str
    folder_path: str
    kind: str
    dst: str
    url: str | None
    season: int | None
    status: str
    error_message: str | None
    created_at_ms: int
    updated_at_ms: int


@dataclass(frozen=True, slots=True)
class Plan:
    id: int
    library_id: int
    kind: str
    mode: str
    status: str
    undo_of_plan_id: int | None
    summary: dict[str, object]
    created_at_ms: int
    confirmed_at_ms: int | None
    executed_at_ms: int | None
    undone_at_ms: int | None
    updated_at_ms: int
    items: tuple[PlanItem, ...]
    series_sidecars: tuple[SeriesSidecar, ...] = ()
