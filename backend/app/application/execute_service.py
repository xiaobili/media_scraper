from __future__ import annotations

import os
import tempfile
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

from app.adapters.db.repositories.episodes import EpisodeRepository
from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.media_files import MediaFileRepository
from app.adapters.db.repositories.operations import OperationRepository
from app.adapters.db.repositories.plans import PlanRepository
from app.adapters.db.repositories.seasons import SeasonRepository
from app.adapters.db.repositories.series import SeriesRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.storage.base import StorageBackend
from app.adapters.storage.factory import StorageFactory
from app.application.dto import ExecutionSummary
from app.application.ports.image_fetcher import ImageFetcher
from app.clock import now_ms
from app.domain.models.episode import Episode
from app.domain.models.library import Library
from app.domain.models.plan import Plan, PlanItem, SeriesSidecar
from app.domain.models.season import Season
from app.domain.models.series import Series
from app.domain.models.source import SourceEndpoint
from app.domain.services.execution_policy import effective_execution_workers
from app.domain.services.nfo_builder import (
    EpisodeNfoEntry,
    build_episode_nfo,
    build_tvshow_nfo,
)
from app.domain.values.paths import path_identity
from app.errors import Conflict, NotFound, PermissionDenied, StorageError, ValidationError


class ExecuteService:
    def __init__(
        self,
        plans: PlanRepository,
        operations: OperationRepository,
        media_files: MediaFileRepository,
        series: SeriesRepository,
        seasons: SeasonRepository,
        episodes: EpisodeRepository,
        sources: SourceEndpointRepository,
        libraries: LibraryRepository,
        storage_factory: StorageFactory,
        image_fetcher: ImageFetcher | None = None,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._plans = plans
        self._operations = operations
        self._media_files = media_files
        self._series = series
        self._seasons = seasons
        self._episodes = episodes
        self._sources = sources
        self._libraries = libraries
        self._storage_factory = storage_factory
        self._image_fetcher = image_fetcher
        self._clock = clock

    def execute(
        self,
        plan_id: int,
        progress: Callable[[int, int, int], None] | None = None,
        should_cancel: Callable[[], bool] | None = None,
        only_failed: bool = False,
    ) -> ExecutionSummary:
        plan = self._plans.get(plan_id)
        if plan is None:
            raise NotFound("执行计划不存在")
        if plan.kind != "apply":
            raise ValidationError("只能执行 apply 计划")
        library, source, storage = self._storage_for(plan.library_id)
        workers = effective_execution_workers(
            library.execution_concurrency, source.type
        )
        now = self._clock()
        if not self._plans.transition_status(
            plan_id, ["confirmed", "partial", "failed"], "executing", now
        ):
            raise Conflict("计划正在执行或状态不允许执行")

        try:
            total = len(plan.items)
            counts: dict[str, int] = {
                "succeeded": 0,
                "skipped": 0,
                "failed": 0,
                "done": 0,
            }
            series_cache: dict[int, tuple[Series, list[Season], list[Episode]]] = {}
            groups: dict[int | None, list[PlanItem]] = {}
            for item in plan.items:
                groups.setdefault(item.series_id, []).append(item)
            sidecars_by_series: dict[int, list[SeriesSidecar]] = {}
            for sidecar in plan.series_sidecars:
                sidecars_by_series.setdefault(sidecar.series_id, []).append(sidecar)
            series_ids = {
                item.series_id for item in plan.items if item.series_id is not None
            }
            series_ids.update(sidecar.series_id for sidecar in plan.series_sidecars)
            for series_id in series_ids:
                self._load_series(series_id, series_cache)

            sidecar_status = {
                sidecar.id: sidecar.status for sidecar in plan.series_sidecars
            }
            remaining = {
                series_id: len(items) for series_id, items in groups.items()
            }
            state_lock = threading.Lock()
            dir_lock = threading.Lock()
            cancel_event = threading.Event()
            cancel_requested = threading.Event()
            errors: list[BaseException] = []

            def run_series_sidecars(
                series_id: int, representative: PlanItem
            ) -> None:
                for sidecar in sidecars_by_series.get(series_id, []):
                    if cancel_event.is_set():
                        return
                    if only_failed and sidecar_status[sidecar.id] not in {
                        "failed",
                        "pending",
                    }:
                        continue
                    status, error = self._execute_series_sidecar(
                        plan, sidecar, storage, representative, series_cache
                    )
                    sidecar_status[sidecar.id] = status
                    self._plans.update_series_sidecar_status(
                        sidecar.id, status, error, self._clock()
                    )

            def run_item(item: PlanItem, series_id: int | None) -> None:
                if cancel_event.is_set():
                    return
                if should_cancel is not None and should_cancel():
                    cancel_requested.set()
                    cancel_event.set()
                    return
                try:
                    if item.status == "succeeded":
                        status = "succeeded"
                    elif only_failed and item.status not in {"failed", "pending"}:
                        status = "skipped"
                    else:
                        status, error = self._execute_item(
                            plan, item, library, storage, series_cache, dir_lock
                        )
                        self._plans.update_item_status(
                            item.id, status, error, self._clock()
                        )
                except Exception as exc:
                    with state_lock:
                        errors.append(exc)
                    cancel_event.set()
                    return

                with state_lock:
                    counts[status] += 1
                    counts["done"] += 1
                    done = counts["done"]
                    failed_so_far = counts["failed"]
                    if progress is not None:
                        progress(done, total, failed_so_far)

                if series_id is None:
                    return
                with state_lock:
                    remaining[series_id] -= 1
                    trigger = (
                        remaining[series_id] == 0 and not cancel_event.is_set()
                    )
                if trigger:
                    run_series_sidecars(series_id, groups[series_id][0])

            tasks = [
                (item, series_id)
                for series_id, items in groups.items()
                for item in items
            ]
            max_workers = max(1, min(workers, len(tasks)))
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                futures = [
                    pool.submit(run_item, item, series_id)
                    for item, series_id in tasks
                ]
                for future in futures:
                    future.result()

            if errors:
                raise errors[0]
            if cancel_requested.is_set():
                self._plans.transition_status(
                    plan_id, ["executing"], "canceled", self._clock(), executed=True
                )
                return ExecutionSummary(
                    plan_id=plan_id,
                    status="canceled",
                    succeeded=counts["succeeded"],
                    skipped=counts["skipped"],
                    failed=counts["failed"],
                )

            sidecar_failed = sum(
                1 for status in sidecar_status.values() if status == "failed"
            )
            if counts["failed"] == 0 and sidecar_failed == 0:
                final = "completed"
            elif counts["succeeded"] > 0:
                final = "partial"
            else:
                final = "failed"
            self._plans.transition_status(
                plan_id, ["executing"], final, self._clock(), executed=True
            )
        except Exception:
            self._plans.transition_status(
                plan_id, ["executing"], "failed", self._clock(), executed=True
            )
            raise
        return ExecutionSummary(
            plan_id=plan_id,
            status=final,
            succeeded=counts["succeeded"],
            skipped=counts["skipped"],
            failed=counts["failed"],
        )

    def _execute_item(
        self,
        plan: Plan,
        item: PlanItem,
        library: Library,
        storage: StorageBackend,
        series_cache: dict[int, tuple[Series, list[Season], list[Episode]]],
        dir_lock: threading.Lock,
    ) -> tuple[str, str | None]:
        if item.src_path is None or item.dst_path is None:
            return "failed", "计划条目缺少源或目标路径"
        src = item.src_path
        dst = item.dst_path
        source_entry = None
        source_done = False
        try:
            try:
                source_entry = storage.stat(src)
            except (FileNotFoundError, StorageError):
                if storage.exists(dst):
                    source_done = True
                else:
                    return "skipped", "源文件不存在"

            if source_entry is not None:
                if (
                    item.expected_size_bytes is not None
                    and source_entry.size_bytes != item.expected_size_bytes
                ):
                    return "skipped", "源文件大小已变化"
                if (
                    item.expected_mtime_ms is not None
                    and source_entry.mtime_ms != item.expected_mtime_ms
                ):
                    return "skipped", "源文件修改时间已变化"

            if source_done:
                entry = storage.stat(dst)
                if not self._has_video_operation(item.id):
                    self._record(
                        plan,
                        item,
                        op_type="move" if item.action == "archive" else "rename",
                        src=src,
                        dst=dst,
                        size=entry.size_bytes,
                        mtime=entry.mtime_ms,
                        created_object=False,
                    )
        except Exception as exc:
            return "failed", str(exc)

        try:
            self._ensure_dirs(
                storage, library, plan, item, PurePosixPath(dst).parent, dir_lock
            )
            same_file = path_identity(src) == path_identity(dst)
            video_changed = False
            if not source_done:
                if storage.exists(dst):
                    if not same_file:
                        return "skipped", "目标已存在"
                else:
                    op_type = "move" if item.action == "archive" else "rename"
                    storage.rename(src, dst, overwrite=False)
                    video_changed = True
                    self._record(
                        plan,
                        item,
                        op_type=op_type,
                        src=src,
                        dst=dst,
                        size=source_entry.size_bytes if source_entry else None,
                        mtime=source_entry.mtime_ms if source_entry else None,
                        created_object=False,
                    )
        except Exception as exc:
            return "failed", str(exc)

        try:
            sidecar_status = self._write_sidecars(
                plan, item, library, storage, series_cache
            )
        except Exception as exc:
            return "failed", str(exc)
        if sidecar_status == "failed":
            return "failed", "单集级产物写入失败"
        if source_done or video_changed or sidecar_status == "succeeded":
            return "succeeded", None
        return "skipped", "视频无需变更，产物已存在"

    def _has_video_operation(self, item_id: int) -> bool:
        return any(
            operation.op_type in {"rename", "move"}
            and operation.status == "succeeded"
            for operation in self._operations.list_by_item(item_id)
        )

    def _ensure_dirs(
        self,
        storage: StorageBackend,
        library: Library,
        plan: Plan,
        item: PlanItem,
        target_dir: PurePosixPath,
        dir_lock: threading.Lock,
    ) -> None:
        root = PurePosixPath(library.root_path)
        try:
            relative = target_dir.relative_to(root)
        except ValueError as exc:
            raise StorageError("目标路径超出媒体库根路径") from exc
        with dir_lock:
            current = root
            for part in relative.parts:
                current = current / part
                if not storage.exists(str(current)):
                    created = storage.mkdir(str(current), exist_ok=True)
                    if created:
                        self._record(
                            plan,
                            item,
                            op_type="mkdir",
                            src=None,
                            dst=str(current),
                            size=None,
                            mtime=None,
                            created_object=True,
                        )

    def _write_sidecars(
        self,
        plan: Plan,
        item: PlanItem,
        library: Library,
        storage: StorageBackend,
        series_cache: dict[int, tuple[Series, list[Season], list[Episode]]],
    ) -> str:
        episode_nfo = item.sidecars.get("episode_nfo")
        images = item.sidecars.get("images")
        if not isinstance(episode_nfo, dict) and not isinstance(images, list):
            return "skipped"

        media_file = self._media_files.get(item.media_file_id)
        if media_file is None or media_file.series_id is None:
            return "skipped"
        series, seasons, episodes = self._load_series(media_file.series_id, series_cache)

        statuses: list[str] = []
        if isinstance(episode_nfo, dict) and isinstance(episode_nfo.get("dst"), str):
            entries = self._episode_entries(
                series,
                seasons,
                episodes,
                media_file.episode_title_hint,
                episode_nfo,
            )
            content = build_episode_nfo(series, entries).encode("utf-8")
            written = self._upload_bytes(
                plan, item, storage, episode_nfo["dst"], content
            )
            statuses.append("succeeded" if written else "skipped")

        if isinstance(images, list):
            for spec in images:
                if not isinstance(spec, dict) or spec.get("kind") != "thumb":
                    continue
                url = spec.get("url")
                dst = spec.get("dst")
                if not isinstance(url, str) or not isinstance(dst, str):
                    continue
                statuses.append(self._upload_image(plan, item, storage, url, dst))

        if "failed" in statuses:
            return "failed"
        if "succeeded" in statuses:
            return "succeeded"
        return "skipped"

    def _execute_series_sidecar(
        self,
        plan: Plan,
        sidecar: SeriesSidecar,
        storage: StorageBackend,
        representative: PlanItem,
        series_cache: dict[int, tuple[Series, list[Season], list[Episode]]],
    ) -> tuple[str, str | None]:
        try:
            if storage.exists(sidecar.dst):
                return "skipped", None
            if sidecar.kind == "series_nfo":
                series, seasons, episodes = self._load_series(
                    sidecar.series_id, series_cache
                )
                series_ids_with_poster = {
                    series_sidecar.series_id
                    for series_sidecar in plan.series_sidecars
                    if series_sidecar.kind == "poster"
                }
                series_ids_with_fanart = {
                    series_sidecar.series_id
                    for series_sidecar in plan.series_sidecars
                    if series_sidecar.kind == "fanart"
                }
                content = build_tvshow_nfo(
                    series,
                    seasons,
                    episodes,
                    poster=sidecar.series_id in series_ids_with_poster,
                    fanart=sidecar.series_id in series_ids_with_fanart,
                ).encode("utf-8")
                written = self._upload_bytes(
                    plan, representative, storage, sidecar.dst, content
                )
                return ("succeeded", None) if written else ("skipped", None)
            if sidecar.kind in {"poster", "fanart", "season_poster"}:
                if sidecar.url is None:
                    return "failed", "剧集级图片缺少 URL"
                status = self._upload_image(
                    plan, representative, storage, sidecar.url, sidecar.dst
                )
                return status, None
            return "failed", f"未知的剧集级产物类型: {sidecar.kind}"
        except Exception as exc:
            self._record(
                plan,
                representative,
                op_type="upload",
                src=None,
                dst=sidecar.dst,
                size=None,
                mtime=None,
                created_object=False,
                status="failed",
                error_message=str(exc),
            )
            return "failed", str(exc)

    def _load_series(
        self,
        series_id: int,
        cache: dict[int, tuple[Series, list[Season], list[Episode]]],
    ) -> tuple[Series, list[Season], list[Episode]]:
        if series_id not in cache:
            series = self._series.get(series_id)
            if series is None:
                raise NotFound("剧集不存在")
            cache[series_id] = (
                series,
                self._seasons.list_by_series(series_id),
                self._episodes.list_by_series(series_id),
            )
        return cache[series_id]

    @staticmethod
    def _episode_entries(
        series: Series,
        seasons: list[Season],
        episodes: list[Episode],
        hint: str | None,
        spec: dict[str, object],
    ) -> list[EpisodeNfoEntry]:
        season_number = spec.get("season")
        start = spec.get("episode_start")
        end = spec.get("episode_end")
        if not isinstance(season_number, int) or not isinstance(start, int):
            return []
        end = end if isinstance(end, int) else start
        season_ids = {season.id: season.season_number for season in seasons}
        by_number = {
            episode.episode_number: episode
            for episode in episodes
            if season_ids.get(episode.season_id) == season_number
        }
        entries: list[EpisodeNfoEntry] = []
        for number in range(start, end + 1):
            episode = by_number.get(number)
            entries.append(
                EpisodeNfoEntry(
                    season_number=season_number,
                    episode_number=number,
                    title=episode.title if episode else (hint if number == start else None),
                    overview=episode.overview if episode else None,
                    air_date=episode.air_date if episode else None,
                    runtime_minutes=episode.runtime_minutes if episode else None,
                    rating=episode.rating if episode else None,
                    still_url=episode.still_url if episode else None,
                )
            )
        return entries

    def _upload_bytes(
        self,
        plan: Plan,
        item: PlanItem,
        storage: StorageBackend,
        dst: str,
        content: bytes,
    ) -> bool:
        descriptor, temp_name = tempfile.mkstemp(prefix="ms-nfo-", suffix=".tmp")
        temp = Path(temp_name)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                storage.upload(str(temp), dst, overwrite=False)
            except FileExistsError:
                return False
            entry = storage.stat(dst)
            self._record(
                plan,
                item,
                op_type="upload",
                src=None,
                dst=dst,
                size=entry.size_bytes,
                mtime=entry.mtime_ms,
                created_object=True,
            )
            return True
        finally:
            temp.unlink(missing_ok=True)

    def _upload_image(
        self,
        plan: Plan,
        item: PlanItem,
        storage: StorageBackend,
        url: str,
        dst: str,
    ) -> str:
        if self._image_fetcher is None:
            return "skipped"
        if storage.exists(dst):
            return "skipped"
        try:
            temp = self._image_fetcher.fetch(url)
        except Exception as exc:
            self._record(
                plan,
                item,
                op_type="upload",
                src=None,
                dst=dst,
                size=None,
                mtime=None,
                created_object=False,
                status="failed",
                error_message=str(exc),
            )
            return "failed"
        try:
            try:
                storage.upload(str(temp), dst, overwrite=False)
            except FileExistsError:
                return "skipped"
            entry = storage.stat(dst)
            self._record(
                plan,
                item,
                op_type="upload",
                src=None,
                dst=dst,
                size=entry.size_bytes,
                mtime=entry.mtime_ms,
                created_object=True,
            )
            return "succeeded"
        finally:
            temp.unlink(missing_ok=True)

    def _record(
        self,
        plan: Plan,
        item: PlanItem,
        *,
        op_type: str,
        src: str | None,
        dst: str | None,
        size: int | None,
        mtime: int | None,
        created_object: bool,
        status: str = "succeeded",
        error_message: str | None = None,
    ) -> None:
        library = self._libraries.get(plan.library_id)
        if library is None:
            raise NotFound("媒体库不存在")
        self._operations.append(
            plan_id=plan.id,
            plan_item_id=item.id,
            endpoint_id=library.endpoint_id,
            seq=self._operations.next_seq(item.id),
            op_type=op_type,
            src_path=src,
            dst_path=dst,
            size_bytes=size,
            mtime_ms=mtime,
            created_object=created_object,
            status=status,
            error_message=error_message,
            now_ms=self._clock(),
        )

    def _storage_for(
        self, library_id: int
    ) -> tuple[Library, SourceEndpoint, StorageBackend]:
        library = self._libraries.get(library_id)
        if library is None:
            raise NotFound("媒体库不存在")
        source = self._sources.get(library.endpoint_id)
        if source is None:
            raise NotFound("媒体源端点不存在")
        if not source.writable or not source.capabilities.can_write:
            raise PermissionDenied("媒体库为只读，不能执行写入")
        return library, source, self._storage_factory.for_source(source)
