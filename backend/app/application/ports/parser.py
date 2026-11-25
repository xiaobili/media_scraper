from __future__ import annotations

from typing import Protocol

from app.domain.values.media_type import MediaType
from app.domain.values.parse_result import ParseResult


class FilenameParser(Protocol):
    def parse(self, relative_path: str, media_type: MediaType) -> ParseResult: ...
