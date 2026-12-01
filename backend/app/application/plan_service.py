from __future__ import annotations

from collections.abc import Callable

from app.adapters.db.repositories.episodes import EpisodeRepository
from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.media_files import MediaFileRepository
from app.adapters.db.repositories.plans import PlanRepository
from app.adapters.db.repositories.seasons import SeasonRepository
from app.adapters.db.repositories.series import SeriesRepository
from app.clock import now_ms
from app.domain.models.episode import Episode
from app.domain.models.plan import Plan
from app.domain.services.plan_builder import PlanEntry, build_plan
from app.errors import Conflict, NotFound, ValidationError

_MODES = {"rename_in_place", "archive"}
_PLAN_STATUSES = {
    "draft",
    "confirmed",
    "executing",
    "completed",
    "partial",
    "failed",
    "canceled",
    "undoing",
    "undone",
    "partially_undone",
}


class PlanService:
    def __init__(
        self,
        libraries: LibraryRepository,
        media_files: MediaFileRepository,
        series: SeriesRepository,
        seasons: SeasonRepository,
        episodes: EpisodeRepository,
        plans: PlanRepository,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._libraries = libraries
        self._media_files = media_files
        self._series = series
        self._seasons = seasons
        self._episodes = episodes
        self._plans = plans
        self._clock = clock

    def build(
        self,
        library_id: int,
        mode: str,
        progress: Callable[[int, int], None] | None = None,
        series_ids: list[int] | None = None,
    ) -> Plan:
        if mode not in _MODES:
            raise ValidationError("mode 必须是 rename_in_place 或 archive")
        library = self._libraries.get(library_id)
        if library is None:
            raise NotFound("媒体库不存在")

        series_map = {item.id: item for item in self._series.list_by_library(library_id)}
        season_numbers: dict[int, int] = {}
        season_posters: dict[tuple[int, int], str | None] = {}
        episodes_by_key: dict[tuple[int, int, int], Episode] = {}
        for series_id in series_map:
            for season_item in self._seasons.list_by_series(series_id):
                season_numbers[season_item.id] = season_item.season_number
                season_posters[(series_id, season_item.season_number)] = (
                    season_item.poster_url
                )
            for episode_item in self._episodes.list_by_series(series_id):
                season_number = season_numbers.get(episode_item.season_id)
                if season_number is None:
                    continue
                episodes_by_key[
                    (series_id, season_number, episode_item.episode_number)
                ] = episode_item

        entries: list[PlanEntry] = []
        media_files = self._media_files.list_by_library(library_id)
        if series_ids is not None:
            requested_series_ids = set(series_ids)
            media_files = [
                media_file
                for media_file in media_files
                if media_file.series_id in requested_series_ids
            ]
        total = len(media_files)
        for index, media_file in enumerate(media_files, start=1):
            if (
                media_file.index_state == "active"
                and media_file.parse_state in {"parsed", "manual"}
                and media_file.series_id is not None
            ):
                matched_series = series_map.get(media_file.series_id)
                if matched_series is not None and matched_series.match_state in {
                    "matched",
                    "locked",
                }:
                    season_number = (
                        media_file.season_number
                        if media_file.season_number is not None
                        else 1
                    )
                    matched_episode = episodes_by_key.get(
                        (matched_series.id, season_number, media_file.episode_start or 0)
                    )
                    entries.append(
                        PlanEntry(
                            series=matched_series,
                            media_file=media_file,
                            episode_title=(
                                matched_episode.title
                                if matched_episode is not None
                                else media_file.episode_title_hint
                            ),
                            episode_still_url=(
                                matched_episode.still_url
                                if matched_episode is not None
                                else None
                            ),
                            season_poster_url=season_posters.get(
                                (matched_series.id, season_number)
                            ),
                        )
                    )
            if progress is not None:
                progress(index, total)

        if not entries:
            raise ValidationError("没有可执行的文件，请先完成扫描与匹配")
        try:
            result = build_plan(library, mode, entries)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        items = result.items
        summary: dict[str, object] = {
            "items": len(items),
            "rename": sum(1 for item in items if item.action == "rename"),
            "archive": sum(1 for item in items if item.action == "archive"),
        }
        return self._plans.create(
            library_id=library_id,
            kind="apply",
            mode=mode,
            undo_of_plan_id=None,
            summary=summary,
            items=items,
            series_sidecars=result.series_sidecars,
            now_ms=self._clock(),
        )

    def confirm(self, plan_id: int) -> Plan:
        plan = self.get(plan_id)
        if plan.kind not in {"apply", "strm"}:
            raise Conflict("只有 apply 或 strm 计划可以确认")
        if not self._plans.transition_status(
            plan_id, ["draft"], "confirmed", self._clock(), confirmed=True
        ):
            raise Conflict("只有草稿计划可以确认")
        return self.get(plan_id)

    def get(self, plan_id: int) -> Plan:
        plan = self._plans.get(plan_id)
        if plan is None:
            raise NotFound("执行计划不存在")
        return plan

    def list_by_library(self, library_id: int) -> list[Plan]:
        if self._libraries.get(library_id) is None:
            raise NotFound("媒体库不存在")
        return self._plans.list_by_library(library_id)

    def list_page(
        self,
        *,
        library_id: int | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Plan], int]:
        if library_id is not None and self._libraries.get(library_id) is None:
            raise NotFound("媒体库不存在")
        if status is not None and status not in _PLAN_STATUSES:
            raise ValidationError("未知的计划状态")
        page = max(page, 1)
        page_size = min(max(page_size, 1), 200)
        return self._plans.list_page(
            library_id=library_id,
            status=status,
            limit=page_size,
            offset=(page - 1) * page_size,
        )
