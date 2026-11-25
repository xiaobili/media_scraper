from __future__ import annotations

from collections.abc import Callable

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.series import SeriesRepository
from app.application.dto import ScrapeSummary
from app.application.provider_registry import ProviderRegistry
from app.clock import now_ms
from app.errors import NotFound, ValidationError


class ScrapeService:
    def __init__(
        self,
        series: SeriesRepository,
        libraries: LibraryRepository,
        registry: ProviderRegistry,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._series = series
        self._libraries = libraries
        self._registry = registry
        self._clock = clock

    def scrape_series(
        self,
        series_id: int,
        language: str | None = None,
        progress: Callable[[int, int], None] | None = None,
    ) -> ScrapeSummary:
        series = self._series.get(series_id)
        if series is None:
            raise NotFound("剧集不存在")
        if series.provider is None or series.provider_subject_id is None:
            raise ValidationError("剧集尚未匹配，不能刮削")
        library = self._libraries.get(series.library_id)
        if library is None:
            raise NotFound("媒体库不存在")

        provider = self._registry.get(series.provider)
        metadata = provider.get_series(
            series.provider_subject_id,
            language or library.language,
        )
        if progress is not None:
            progress(1, 2)
        self._series.replace_metadata(series_id, metadata, self._clock())
        if progress is not None:
            progress(2, 2)
        return ScrapeSummary(
            provider=metadata.provider,
            subject_id=metadata.subject_id,
            seasons=len(metadata.seasons),
            episodes=sum(len(season.episodes) for season in metadata.seasons),
        )
