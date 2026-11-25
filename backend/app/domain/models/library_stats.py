from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LibraryStats:
    series: int = 0
    episodes: int = 0
    unrecognized: int = 0
    review_pending: int = 0
    missing_files: int = 0
