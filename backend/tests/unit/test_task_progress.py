from __future__ import annotations

from app.application.plan_service import PlanService
from app.application.scrape_service import ScrapeService
from app.domain.models.library import Library
from app.domain.models.media_file import MediaFile
from app.domain.models.plan import Plan
from app.domain.models.series import Series
from app.domain.values.media_type import MediaType
from app.domain.values.metadata import SeriesMetadata


def make_library(root: str = "/tv") -> Library:
    return Library(
        id=1,
        name="TV",
        endpoint_id=1,
        root_path=root,
        media_type=MediaType.TV,
        default_provider="tmdb",
        provider_fallback=[],
        language="zh-CN",
        exclusions={},
        templates={},
        scan_schedule=None,
        auto_execute=False,
        writable=True,
        last_scan_at_ms=None,
        created_at_ms=1,
        updated_at_ms=1,
    )


def make_series() -> Series:
    return Series(
        id=10,
        library_id=1,
        folder_path="/tv/Show",
        parsed_title="Show",
        parsed_year=2008,
        media_type=MediaType.TV,
        provider="tmdb",
        provider_subject_id="1396",
        match_state="matched",
        confidence=1.0,
        title="Show",
        original_title="Show",
        overview=None,
        premiered_date=None,
        status=None,
        rating=None,
        votes=None,
        genres=[],
        studios=[],
        actors=[],
        external_ids={},
        poster_url=None,
        fanart_url=None,
        total_seasons=None,
        total_episodes=None,
        last_scraped_at_ms=None,
        created_at_ms=1,
        updated_at_ms=1,
    )


def make_media_file(
    file_id: int,
    *,
    season: int | None = None,
    parent: str | None = None,
    path: str | None = None,
    name: str | None = None,
    episode_end: int | None = None,
) -> MediaFile:
    season_number = 1 if season is None else season
    parent_path = parent if parent is not None else "/tv/Show/Season 01"
    file_name = name if name is not None else f"Show.S01E0{file_id}.mkv"
    file_path = path if path is not None else f"{parent_path}/{file_name}"
    return MediaFile(
        id=file_id,
        library_id=1,
        endpoint_id=1,
        series_id=10,
        path=file_path,
        parent_path=parent_path,
        name=file_name,
        ext=".mkv",
        size_bytes=1,
        mtime_ms=1,
        season_number=season_number,
        episode_start=file_id,
        episode_end=episode_end,
        episode_title_hint=None,
        quality=None,
        source_tag=None,
        video_codec=None,
        audio_codec=None,
        release_group=None,
        subtitle_language=None,
        version=None,
        parse_state="parsed",
        parse_confidence=None,
        index_state="active",
        last_scan_task_id=None,
        created_at_ms=1,
        updated_at_ms=1,
    )


class ScrapeSeriesStore:
    def __init__(self, series: Series) -> None:
        self.series = series
        self.saved: tuple[int, SeriesMetadata, int] | None = None

    def get(self, series_id: int) -> Series | None:
        return self.series if series_id == self.series.id else None

    def replace_metadata(
        self, series_id: int, metadata: SeriesMetadata, now_ms: int
    ) -> None:
        self.saved = (series_id, metadata, now_ms)


class LibraryStore:
    def __init__(self, library: Library) -> None:
        self.library = library

    def get(self, library_id: int) -> Library | None:
        return self.library if library_id == self.library.id else None


class Registry:
    def __init__(self, provider: object) -> None:
        self.provider = provider

    def get(self, key: str) -> object:
        return self.provider


class MetadataProvider:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def get_series(self, subject_id: str, language: str) -> SeriesMetadata:
        self.calls.append((subject_id, language))
        return SeriesMetadata(
            provider="tmdb",
            subject_id=subject_id,
            media_type=MediaType.TV,
            title="Show",
        )


def test_scrape_reports_fetch_and_persist_progress() -> None:
    series = make_series()
    provider = MetadataProvider()
    service = ScrapeService(
        ScrapeSeriesStore(series),  # type: ignore[arg-type]
        LibraryStore(make_library()),  # type: ignore[arg-type]
        Registry(provider),  # type: ignore[arg-type]
    )
    calls: list[tuple[int, int]] = []

    summary = service.scrape_series(
        series.id, progress=lambda done, total: calls.append((done, total))
    )

    assert calls == [(1, 2), (2, 2)]
    assert provider.calls == [("1396", "zh-CN")]
    assert summary.subject_id == "1396"


class PlanSeriesStore:
    def __init__(self, series: Series) -> None:
        self.series = series

    def list_by_library(self, library_id: int) -> list[Series]:
        return [self.series]


class EmptySeasonStore:
    def list_by_series(self, series_id: int) -> list[object]:
        return []


class EmptyEpisodeStore:
    def list_by_series(self, series_id: int) -> list[object]:
        return []


class MediaFileStore:
    def __init__(self, files: list[MediaFile]) -> None:
        self.files = files

    def list_by_library(self, library_id: int) -> list[MediaFile]:
        return self.files


class PlanStore:
    def __init__(self) -> None:
        self.summary: dict[str, object] | None = None

    def create(
        self,
        *,
        library_id: int,
        kind: str,
        mode: str,
        undo_of_plan_id: int | None,
        summary: dict[str, object],
        items: list[object],
        series_sidecars: object = (),
        now_ms: int,
    ) -> Plan:
        self.summary = summary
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


def test_plan_build_reports_progress_per_media_file() -> None:
    files = [make_media_file(file_id) for file_id in (1, 2, 3)]
    service = PlanService(
        LibraryStore(make_library()),  # type: ignore[arg-type]
        MediaFileStore(files),  # type: ignore[arg-type]
        PlanSeriesStore(make_series()),  # type: ignore[arg-type]
        EmptySeasonStore(),  # type: ignore[arg-type]
        EmptyEpisodeStore(),  # type: ignore[arg-type]
        PlanStore(),  # type: ignore[arg-type]
    )
    calls: list[tuple[int, int]] = []

    plan = service.build(
        1, "rename_in_place", progress=lambda done, total: calls.append((done, total))
    )

    assert calls == [(1, 3), (2, 3), (3, 3)]
    assert plan.summary["items"] == 3
