from __future__ import annotations

from collections.abc import Callable

from app.adapters.db.repositories.episodes import EpisodeRepository
from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.media_files import MediaFileRepository
from app.adapters.db.repositories.plans import PlanRepository
from app.adapters.db.repositories.seasons import SeasonRepository
from app.adapters.db.repositories.series import SeriesRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.db.repositories.strm_artifacts import StrmArtifactRepository
from app.adapters.storage.factory import StorageFactory
from app.clock import now_ms
from app.domain.models.plan import NewPlanItem, Plan
from app.domain.services.strm_planner import expected_artifacts
from app.domain.services.strm_reconcile import (
    StrmActualFile,
    StrmChange,
    plan_changes,
)
from app.domain.values.media_type import MediaType
from app.domain.values.paths import path_key
from app.domain.values.strm import (
    compact_strm_mirror_config,
    resolve_strm_mirror_config,
)
from app.errors import NotFound, ValidationError

_STRM_MEDIA_TYPES = {MediaType.TV, MediaType.ANIME}
STRM_NO_CHANGES_MESSAGE = "镜像已是最新，没有需要变更的条目"


class StrmPlanService:
    def __init__(
        self,
        libraries: LibraryRepository,
        media_files: MediaFileRepository,
        series: SeriesRepository,
        seasons: SeasonRepository,
        episodes: EpisodeRepository,
        plans: PlanRepository,
        artifacts: StrmArtifactRepository,
        sources: SourceEndpointRepository,
        storage_factory: StorageFactory,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._libraries = libraries
        self._media_files = media_files
        self._series = series
        self._seasons = seasons
        self._episodes = episodes
        self._plans = plans
        self._artifacts = artifacts
        self._sources = sources
        self._storage_factory = storage_factory
        self._clock = clock

    def build(
        self,
        library_id: int,
        progress: Callable[[int, int], None] | None = None,
        series_ids: list[int] | None = None,
        cleanup: bool = False,
    ) -> Plan | None:
        library = self._libraries.get(library_id)
        if library is None:
            raise NotFound("媒体库不存在")
        if library.media_type not in _STRM_MEDIA_TYPES:
            raise ValidationError("只有电视剧或动漫库支持 STRM 镜像")
        source = self._sources.get(library.endpoint_id)
        if source is None:
            raise NotFound("媒体源端点不存在")
        if source.type != "openlist":
            raise ValidationError("只有 OpenList 源媒体库支持 STRM 镜像")
        config = resolve_strm_mirror_config(library.strm)
        if config is None:
            raise ValidationError("媒体库未配置 STRM 镜像")
        base_url = source.strm_base_url or source.base_url
        if not base_url:
            raise ValidationError("源端点缺少可用的公开基址")
        destination = self._sources.get(config.endpoint_id)
        if destination is None:
            raise NotFound("镜像目标端点不存在")
        if destination.type != (
            "local" if config.mode == "local_mirror" else "openlist"
        ):
            raise ValidationError("镜像目标端点类型与模式不匹配")
        storage = self._storage_factory.for_source(destination)

        all_series = self._series.list_by_library(library_id)
        all_media = self._media_files.list_by_library(library_id)
        series_by_id = {row.id: row for row in all_series}
        if series_ids is not None and not series_ids:
            raise ValidationError("没有指定要处理的剧集")
        scope_ids = (
            set(series_ids) if series_ids is not None else set(series_by_id)
        )
        scope_series = [row for row in all_series if row.id in scope_ids]
        media_in_scope = [
            media for media in all_media if media.series_id in scope_ids
        ]
        active_series_ids = {
            media.series_id
            for media in all_media
            if media.series_id is not None and media.index_state == "active"
        }
        eligible_series_ids = {
            media.series_id
            for media in media_in_scope
            if media.series_id is not None
            and media.index_state == "active"
            and media.parse_state in {"parsed", "manual"}
            and (row := series_by_id.get(media.series_id)) is not None
            and row.match_state in {"matched", "locked"}
        }
        representative: dict[int, int] = {}
        for media in all_media:
            if media.series_id is None:
                continue
            representative[media.series_id] = min(
                representative.get(media.series_id, media.id), media.id
            )
        seasons_by_series = {
            row.id: self._seasons.list_by_series(row.id) for row in scope_series
        }
        episodes_by_series = {
            row.id: self._episodes.list_by_series(row.id) for row in scope_series
        }

        expected = (
            []
            if cleanup
            else expected_artifacts(
                library=library,
                config=config,
                base_url=base_url,
                url_template=source.strm_url_template,
                series=scope_series,
                media_files=media_in_scope,
                seasons_by_series=seasons_by_series,
                episodes_by_series=episodes_by_series,
            )
        )
        actual: dict[str, StrmActualFile] = {}
        if storage.exists(config.root_path):
            for entry in storage.list_files(config.root_path):
                actual[path_key(entry.path)] = StrmActualFile(
                    path=entry.path,
                    size_bytes=entry.size_bytes,
                    mtime_ms=entry.mtime_ms,
                )
        registered = self._artifacts.list_by_library(library_id, states=["active"])
        changes = plan_changes(
            expected=expected,
            registered=registered,
            actual=actual,
            media_files_by_path={path_key(media.path): media for media in all_media},
            series_by_id=series_by_id,
            eligible_series_ids=eligible_series_ids,
            active_series_ids=active_series_ids,
            representative_media_file_by_series=representative,
            write_options=config.write_options,
            force_delete=cleanup,
            scoped_series_ids=(
                set(series_ids) if series_ids is not None else None
            ),
        )
        if not changes:
            return None

        media_by_id = {media.id: media for media in all_media}
        grouped: dict[int, list[StrmChange]] = {}
        for change in changes:
            grouped.setdefault(change.media_file_id, []).append(change)
        items: list[NewPlanItem] = []
        for media_file_id, group in grouped.items():
            owner_media = media_by_id.get(media_file_id)
            primary = next(
                (change for change in group if change.kind == "strm"),
                group[0],
            )
            strm_change = next(
                (change for change in group if change.kind == "strm"), None
            )
            url = (
                strm_change.content_text.rstrip("\n")
                if strm_change is not None and strm_change.content_text
                else None
            )
            items.append(
                NewPlanItem(
                    media_file_id=media_file_id,
                    action="strm",
                    src_path=primary.source_path
                    or (owner_media.path if owner_media else ""),
                    dst_path=primary.dst_path,
                    sidecars={
                        "strm": {
                            "url": url,
                            "changes": [_change_payload(change) for change in group],
                        }
                    },
                    expected_size_bytes=None,
                    expected_mtime_ms=None,
                )
            )
        if progress is not None:
            total = len(media_in_scope)
            for index in range(1, total + 1):
                progress(index, total)

        summary = {
            "items": len(items),
            "strm_create": _count(changes, "create"),
            "strm_update": _count(changes, "update"),
            "strm_delete": _count(changes, "delete"),
            "conflicts": _count(changes, "conflict"),
            "artifacts": len(changes),
            "strm": compact_strm_mirror_config(config),
        }
        return self._plans.create(
            library_id=library_id,
            kind="strm",
            mode=config.mode,
            undo_of_plan_id=None,
            summary=summary,
            items=items,
            now_ms=self._clock(),
        )


def _count(changes: list[StrmChange], change: str) -> int:
    return sum(1 for item in changes if item.change == change)


def _change_payload(change: StrmChange) -> dict[str, object]:
    payload: dict[str, object] = {
        "kind": change.kind,
        "change": change.change,
        "dst": change.dst_path,
        "status": "pending",
    }
    if change.content_text is not None:
        payload["content"] = change.content_text
    if change.source_url is not None:
        payload["source_url"] = change.source_url
    if change.previous_content is not None:
        payload["previous_content"] = change.previous_content
    if change.previous_sha256 is not None:
        payload["previous_sha256"] = change.previous_sha256
    if change.previous_size_bytes is not None:
        payload["previous_size_bytes"] = change.previous_size_bytes
    if change.previous_mtime_ms is not None:
        payload["previous_mtime_ms"] = change.previous_mtime_ms
    if change.reason is not None:
        payload["reason"] = change.reason
    return payload
