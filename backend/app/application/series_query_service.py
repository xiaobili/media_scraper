from __future__ import annotations

from app.adapters.db.repositories.episodes import EpisodeRepository
from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.media_files import MediaFileRepository
from app.adapters.db.repositories.seasons import SeasonRepository
from app.adapters.db.repositories.series import SeriesRepository
from app.domain.models.episode import Episode
from app.domain.models.media_file import MediaFile
from app.domain.models.season import Season
from app.domain.models.series import Series
from app.errors import NotFound, ValidationError

_MATCH_STATES = {"unmatched", "low_confidence", "matched", "locked", "ignored"}


class SeriesQueryService:
    def __init__(
        self,
        series: SeriesRepository,
        libraries: LibraryRepository,
        seasons: SeasonRepository,
        episodes: EpisodeRepository,
        media_files: MediaFileRepository,
    ) -> None:
        self._series = series
        self._libraries = libraries
        self._seasons = seasons
        self._episodes = episodes
        self._media_files = media_files

    def list_page(
        self,
        library_id: int,
        *,
        state: str | None,
        query: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Series], int]:
        if self._libraries.get(library_id) is None:
            raise NotFound("媒体库不存在")
        if state is not None and state not in _MATCH_STATES:
            raise ValidationError("未知的匹配状态")
        page = max(page, 1)
        page_size = min(max(page_size, 1), 200)
        return self._series.list_page(
            library_id,
            states=[state] if state else None,
            query=query,
            limit=page_size,
            offset=(page - 1) * page_size,
        )

    def get_detail(self, series_id: int) -> tuple[Series, list[Season], list[Episode]]:
        series = self._series.get(series_id)
        if series is None:
            raise NotFound("剧集不存在")
        return (
            series,
            self._seasons.list_by_series(series_id),
            self._episodes.list_by_series(series_id),
        )

    def list_files(self, series_id: int) -> list[MediaFile]:
        if self._series.get(series_id) is None:
            raise NotFound("剧集不存在")
        return self._media_files.list_by_series(series_id)
