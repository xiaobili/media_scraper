from __future__ import annotations

from pathlib import Path
from typing import Protocol


class ImageFetcher(Protocol):
    def fetch(self, url: str) -> Path: ...
