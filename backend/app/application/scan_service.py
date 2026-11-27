from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from app.adapters.db.engine import Database
from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.media_files import (
    IndexedFileState,
    MediaFileRepository,
)
from app.adapters.db.repositories.series import SeriesRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.storage.factory import StorageFactory
from app.application.ports.parser import FilenameParser
from app.clock import now_ms
from app.domain.models.library import Library
from app.domain.services.exclusions import ExclusionRules
from app.domain.services.media_layout import series_relative_folder
from app.domain.values.parse_result import ParseResult
from app.domain.values.paths import is_within, normalize_path, path_key
from app.errors import NotFound, StorageError


@dataclass(slots=True)
class ScanResult:
    scanned_files: int = 0
    indexed: int = 0
    parsed: int = 0
    unrecognized: int = 0
    unchanged: int = 0
    excluded: int = 0
    non_video: int = 0
    series_count: int = 0
    missing: int = 0


@dataclass(frozen=True, slots=True)
class _PendingFile:
    entry_path: str
    relative_path: str
    parent_path: str
    name: str
    ext: str
    size_bytes: int
    mtime_ms: int
    parse: ParseResult
    series_folder: str | None


class ScanService:
    def __init__(
        self,
        database: Database,
        sources: SourceEndpointRepository,
        libraries: LibraryRepository,
        media_files: MediaFileRepository,
        series: SeriesRepository,
        parser: FilenameParser,
        storage_factory: StorageFactory,
        clock: Callable[[], int] = now_ms,
        batch_size: int = 200,
    ) -> None:
        self._db = database
        self._sources = sources
        self._libraries = libraries
        self._media_files = media_files
        self._series = series
        self._parser = parser
        self._storage_factory = storage_factory
        self._clock = clock
        self._batch_size = batch_size

    def scan_library(
        self,
        library_id: int,
        sub_path: str | None = None,
        progress: Callable[[int, int], None] | None = None,
        full: bool = False,
    ) -> ScanResult:
        library = self._libraries.get(library_id)
        if library is None:
            raise NotFound("媒体库不存在")
        source = self._sources.get(library.endpoint_id)
        if source is None:
            raise NotFound("媒体源端点不存在")

        storage = self._storage_factory.for_source(source)
        scan_root = self._scan_root(library, sub_path)
        if not storage.exists(scan_root):
            raise StorageError("扫描路径不存在")
        rules = ExclusionRules.from_dict(library.exclusions)
        result = ScanResult()
        seen: set[str] = set()
        pending: list[_PendingFile] = []
        now = self._clock()
        entries = list(storage.list_files(scan_root, refresh=True))
        total = len(entries)
        result.scanned_files = total
        library_root = Path(library.root_path).resolve()
        existing_states: dict[str, IndexedFileState] = (
            {} if full else self._media_files.list_index_states(library.id)
        )

        for processed, entry in enumerate(entries, start=1):
            relative_path = (
                Path(entry.path).resolve().relative_to(library_root).as_posix()
            )
            if not rules.is_video(entry.name):
                result.non_video += 1
                continue
            if not rules.allows(relative_path, entry.name, entry.size_bytes):
                result.excluded += 1
                continue

            key = path_key(entry.path)
            state = existing_states.get(key)
            if (
                state is not None
                and state.index_state == "active"
                and state.size_bytes == entry.size_bytes
                and state.mtime_ms == entry.mtime_ms
                and state.parse_state in {"parsed", "unrecognized", "manual"}
            ):
                seen.add(key)
                result.indexed += 1
                result.unchanged += 1
                if processed % self._batch_size == 0 and progress is not None:
                    progress(processed, total)
                continue

            parse = self._parser.parse(relative_path, library.media_type)
            series_folder: str | None = None
            if parse.recognized:
                series_relative, _is_special = series_relative_folder(relative_path)
                series_folder = self._absolute_series_folder(
                    library.root_path, series_relative
                )
            pending.append(
                _PendingFile(
                    entry_path=entry.path,
                    relative_path=relative_path,
                    parent_path=str(PurePosixPath(entry.path).parent),
                    name=entry.name,
                    ext=entry.ext,
                    size_bytes=entry.size_bytes,
                    mtime_ms=entry.mtime_ms,
                    parse=parse,
                    series_folder=series_folder,
                )
            )
            if len(pending) >= self._batch_size:
                self._flush(library, pending, seen, result, now)
                pending = []
                if progress is not None:
                    progress(processed, total)

        if pending:
            self._flush(library, pending, seen, result, now)
        if progress is not None:
            progress(total, total)

        prefix = path_key(scan_root) if sub_path is not None else None
        existing = self._media_files.list_active_ids_and_keys(library.id, prefix)
        missing_ids = [media_id for media_id, key in existing if key not in seen]
        if missing_ids:
            result.missing = self._media_files.mark_missing(missing_ids, now)

        self._libraries.update_last_scan(library.id, now)
        result.series_count = self._series.count_by_library(library.id)
        return result

    def _flush(
        self,
        library: Library,
        pending: list[_PendingFile],
        seen: set[str],
        result: ScanResult,
        now: int,
    ) -> None:
        with self._db.write() as connection:
            for item in pending:
                series_id: int | None = None
                if item.parse.recognized and item.series_folder is not None:
                    series_relative, _special = series_relative_folder(
                        item.relative_path
                    )
                    series_title = (
                        PurePosixPath(series_relative).name
                        if series_relative != "."
                        else (item.parse.title or "")
                    )
                    series = self._series.upsert(
                        library_id=library.id,
                        folder_path=item.series_folder,
                        parsed_title=series_title,
                        parsed_year=item.parse.year,
                        media_type=library.media_type,
                        parse_confidence=item.parse.confidence,
                        now_ms=now,
                        connection=connection,
                    )
                    series_id = series.id
                    result.parsed += 1
                else:
                    result.unrecognized += 1

                self._media_files.upsert(
                    library_id=library.id,
                    endpoint_id=library.endpoint_id,
                    series_id=series_id,
                    path=item.entry_path,
                    parent_path=item.parent_path,
                    name=item.name,
                    ext=item.ext,
                    size_bytes=item.size_bytes,
                    mtime_ms=item.mtime_ms,
                    season_number=item.parse.season,
                    episode_start=item.parse.episode_start,
                    episode_end=item.parse.episode_end,
                    episode_title_hint=item.parse.episode_title,
                    quality=item.parse.quality,
                    source_tag=item.parse.source,
                    video_codec=item.parse.video_codec,
                    audio_codec=item.parse.audio_codec,
                    release_group=item.parse.release_group,
                    subtitle_language=item.parse.subtitle_language,
                    version=item.parse.version,
                    parse_state="parsed" if item.parse.recognized else "unrecognized",
                    parse_confidence=item.parse.confidence,
                    now_ms=now,
                    connection=connection,
                )
                seen.add(path_key(item.entry_path))
                result.indexed += 1

    @staticmethod
    def _absolute_series_folder(root_path: str, relative: str) -> str:
        if relative == ".":
            return root_path
        return str(PurePosixPath(root_path) / relative)

    @staticmethod
    def _scan_root(library: Library, sub_path: str | None) -> str:
        if sub_path is None:
            return library.root_path
        try:
            normalized = normalize_path(str(PurePosixPath(library.root_path) / sub_path))
        except ValueError as exc:
            raise StorageError(str(exc)) from exc
        if not is_within(library.root_path, normalized):
            raise StorageError("扫描路径必须位于媒体库根路径内")
        return normalized
