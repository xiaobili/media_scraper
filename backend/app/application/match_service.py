from __future__ import annotations

from collections.abc import Callable

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.series import SeriesRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.application.dto import MatchSummary, ScoredCandidate
from app.application.provider_registry import ProviderRegistry
from app.clock import now_ms
from app.domain.models.library import Library
from app.domain.models.series import Series
from app.domain.services.match_scorer import score_candidate
from app.domain.values.media_type import MediaType
from app.errors import Conflict, NotFound, ProviderError, ValidationError


class MatchService:
    def __init__(
        self,
        sources: SourceEndpointRepository,
        libraries: LibraryRepository,
        series: SeriesRepository,
        registry: ProviderRegistry,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._sources = sources
        self._libraries = libraries
        self._series = series
        self._registry = registry
        self._clock = clock

    def search_candidates(
        self,
        series_id: int,
        *,
        query: str | None = None,
        provider_key: str | None = None,
    ) -> list[ScoredCandidate]:
        series = self._get_series(series_id)
        library = self._get_library(series.library_id)
        key = provider_key or library.default_provider or "tmdb"
        provider = self._registry.get(key)
        candidates = provider.search(
            query or series.parsed_title,
            series.media_type,
            series.parsed_year,
            library.language,
        )
        scored = [
            ScoredCandidate(
                candidate=candidate,
                confidence=score_candidate(
                    query_title=query or series.parsed_title,
                    query_year=series.parsed_year,
                    media_type=series.media_type,
                    candidate=candidate,
                ),
            )
            for candidate in candidates
        ]
        scored.sort(key=lambda item: item.confidence, reverse=True)
        return scored

    def lock_match(
        self,
        series_id: int,
        *,
        provider_key: str,
        subject_id: str,
        lock: bool = True,
    ) -> Series:
        series = self._get_series(series_id)
        library = self._get_library(series.library_id)
        provider = self._registry.get(provider_key)
        provider.get_series(subject_id, library.language)
        return self._series.update_match(
            series_id,
            provider=provider_key,
            subject_id=subject_id,
            match_state="locked" if lock else "matched",
            confidence=1.0,
            now_ms=self._clock(),
        )

    def clear_match(self, series_id: int) -> Series:
        self._get_series(series_id)
        return self._series.clear_match(series_id, self._clock())

    def ignore_series(self, series_id: int) -> Series:
        series = self._get_series(series_id)
        if series.match_state == "locked":
            raise Conflict("已锁定的匹配不能忽略")
        return self._series.set_ignored(series_id, True, self._clock())

    def unignore_series(self, series_id: int) -> Series:
        self._get_series(series_id)
        return self._series.set_ignored(series_id, False, self._clock())

    def auto_match_library(
        self,
        library_id: int,
        progress: Callable[[int, int], None] | None = None,
        should_cancel: Callable[[], bool] | None = None,
    ) -> MatchSummary:
        library = self._get_library(library_id)
        chain = self._provider_chain(library)
        matched = low_confidence = unmatched = 0
        series_list = self._series.list_by_library(library_id)
        total = len(series_list)
        for index, series in enumerate(series_list, start=1):
            if should_cancel is not None and should_cancel():
                break
            if series.match_state not in {"unmatched", "low_confidence"}:
                if progress is not None:
                    progress(index, total)
                continue
            best: ScoredCandidate | None = None
            for provider_key in chain:
                try:
                    provider = self._registry.get(provider_key)
                    candidates = provider.search(
                        series.parsed_title,
                        series.media_type,
                        series.parsed_year,
                        library.language,
                    )
                except ProviderError:
                    continue
                for candidate in candidates:
                    score = score_candidate(
                        query_title=series.parsed_title,
                        query_year=series.parsed_year,
                        media_type=series.media_type,
                        candidate=candidate,
                    )
                    if best is None or score > best.confidence:
                        best = ScoredCandidate(candidate=candidate, confidence=score)
                if best is not None:
                    break
            if best is None:
                unmatched += 1
                if progress is not None:
                    progress(index, total)
                continue
            if best.confidence >= 0.85:
                self._series.update_match(
                    series.id,
                    provider=best.candidate.provider,
                    subject_id=best.candidate.subject_id,
                    match_state="matched",
                    confidence=best.confidence,
                    now_ms=self._clock(),
                )
                matched += 1
            elif best.confidence >= 0.60:
                self._series.update_match(
                    series.id,
                    provider=best.candidate.provider,
                    subject_id=best.candidate.subject_id,
                    match_state="low_confidence",
                    confidence=best.confidence,
                    now_ms=self._clock(),
                )
                low_confidence += 1
            else:
                unmatched += 1
            if progress is not None:
                progress(index, total)
        return MatchSummary(
            matched=matched,
            low_confidence=low_confidence,
            unmatched=unmatched,
        )

    def _provider_chain(self, library: Library) -> list[str]:
        configured = [library.default_provider or "tmdb", *library.provider_fallback]
        seen: set[str] = set()
        chain: list[str] = []
        for key in configured:
            if key not in seen:
                seen.add(key)
                chain.append(key)
        return chain

    def _get_series(self, series_id: int) -> Series:
        series = self._series.get(series_id)
        if series is None:
            raise NotFound("剧集不存在")
        return series

    def _get_library(self, library_id: int) -> Library:
        library = self._libraries.get(library_id)
        if library is None:
            raise NotFound("媒体库不存在")
        if library.media_type not in {MediaType.TV, MediaType.ANIME, MediaType.MOVIE}:
            raise ValidationError("不支持的媒体类型")
        return library
