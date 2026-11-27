from __future__ import annotations

from dataclasses import replace

import pytest

from app.application.plan_service import PlanService
from app.domain.models.plan import Plan
from app.errors import ValidationError
from tests.unit.test_task_progress import make_library, make_media_file, make_series


class SeriesStore:
    def __init__(self, series: list[object]) -> None:
        self.series = series

    def list_by_library(self, library_id: int) -> list[object]:
        return self.series


class MediaFileStore:
    def __init__(self, files: list[object]) -> None:
        self.files = files

    def list_by_library(self, library_id: int) -> list[object]:
        return self.files


class EmptyStore:
    def list_by_series(self, series_id: int) -> list[object]:
        return []


class PlanStore:
    def __init__(self) -> None:
        self.items: list[object] = []
        self.series_sidecars: list[object] = []

    def create(
        self,
        *,
        library_id: int,
        kind: str,
        mode: str,
        undo_of_plan_id: int | None,
        summary: dict[str, object],
        items: list[object],
        series_sidecars: list[object],
        now_ms: int,
    ) -> Plan:
        self.items = items
        self.series_sidecars = series_sidecars
        return Plan(
            id=1,
            library_id=library_id,
            kind=kind,
            mode=mode,
            status="draft",
            undo_of_plan_id=undo_of_plan_id,
            summary=summary,
            created_at_ms=now_ms,
            confirmed_at_ms=None,
            executed_at_ms=None,
            undone_at_ms=None,
            updated_at_ms=now_ms,
            items=(),
        )


def build_service() -> tuple[PlanService, PlanStore]:
    series_a = make_series()
    series_b = replace(
        series_a,
        id=11,
        folder_path="/tv/Other",
        parsed_title="Other",
        title="Other",
    )
    unmatched = replace(
        series_a,
        id=12,
        folder_path="/tv/Unmatched",
        parsed_title="Unmatched",
        title="Unmatched",
        match_state="unmatched",
    )
    file_a = make_media_file(1)
    file_b = replace(
        make_media_file(2),
        series_id=11,
        path="/tv/Other/Season 01/Other.S01E02.mkv",
        parent_path="/tv/Other/Season 01",
        name="Other.S01E02.mkv",
    )
    file_unmatched = replace(
        make_media_file(3),
        series_id=12,
        path="/tv/Unmatched/Season 01/Unmatched.S01E03.mkv",
        parent_path="/tv/Unmatched/Season 01",
        name="Unmatched.S01E03.mkv",
    )
    plan_store = PlanStore()
    service = PlanService(
        libraries=type("LibraryStore", (), {"get": lambda _self, _id: make_library()})(),  # type: ignore[arg-type]
        media_files=MediaFileStore([file_a, file_b, file_unmatched]),  # type: ignore[arg-type]
        series=SeriesStore([series_a, series_b, unmatched]),  # type: ignore[arg-type]
        seasons=EmptyStore(),  # type: ignore[arg-type]
        episodes=EmptyStore(),  # type: ignore[arg-type]
        plans=plan_store,  # type: ignore[arg-type]
        clock=lambda: 10,
    )
    return service, plan_store


@pytest.mark.parametrize("mode", ["rename_in_place", "archive"])
def test_build_uses_only_requested_series_ids(mode: str) -> None:
    service, plans = build_service()

    service.build(1, mode, series_ids=[11])

    assert [item.media_file_id for item in plans.items] == [2]
    assert {sidecar.series_id for sidecar in plans.series_sidecars} == {11}


def test_build_without_series_ids_includes_all_eligible_series() -> None:
    service, plans = build_service()

    service.build(1, "rename_in_place")

    assert [item.media_file_id for item in plans.items] == [1, 2]
    assert {sidecar.series_id for sidecar in plans.series_sidecars} == {10, 11}


def test_build_with_empty_scope_raises_no_executable_files() -> None:
    service, _plans = build_service()

    with pytest.raises(ValidationError, match="没有可执行的文件"):
        service.build(1, "rename_in_place", series_ids=[])


def test_build_with_unknown_series_ids_does_not_expand_scope() -> None:
    service, _plans = build_service()

    with pytest.raises(ValidationError, match="没有可执行的文件"):
        service.build(1, "rename_in_place", series_ids=[999])


def test_build_excludes_ineligible_files_and_series_from_requested_scope() -> None:
    service, plans = build_service()
    media_files = service._media_files
    media_files.files.extend(
        [
            replace(make_media_file(4), index_state="missing"),
            replace(make_media_file(5), parse_state="unrecognized"),
        ]
    )

    service.build(1, "rename_in_place", series_ids=[10, 12])

    assert [item.media_file_id for item in plans.items] == [1]
    assert {sidecar.series_id for sidecar in plans.series_sidecars} == {10}
