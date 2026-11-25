from __future__ import annotations

from typing import Protocol

from app.domain.values.media_type import MediaType
from app.domain.values.metadata import Candidate, SeriesMetadata


class MetadataProvider(Protocol):
    key: str

    def search(
        self,
        query: str,
        media_type: MediaType,
        year: int | None,
        language: str,
    ) -> list[Candidate]: ...

    def get_series(self, subject_id: str, language: str) -> SeriesMetadata: ...
