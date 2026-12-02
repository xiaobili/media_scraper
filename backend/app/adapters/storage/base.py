from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class StorageEntry:
    path: str
    relative_path: str
    name: str
    size_bytes: int
    mtime_ms: int
    ext: str
    is_dir: bool = False


class StorageBackend(Protocol):
    def list_files(
        self, start: str | None = None, *, refresh: bool = False
    ) -> Iterable[StorageEntry]: ...

    def list_dir(self, path: str) -> list[StorageEntry]: ...

    def exists(self, path: str) -> bool: ...

    def stat(self, path: str) -> StorageEntry: ...

    def mkdir(self, path: str, exist_ok: bool = False) -> bool: ...

    def rename(self, src: str, dst: str, overwrite: bool = False) -> bool: ...

    def move(self, src: str, dst_dir: str, overwrite: bool = False) -> bool: ...

    def upload(self, local_path: str, dst: str, overwrite: bool = False) -> bool: ...

    def delete(self, path: str) -> None: ...

    def is_dir_empty(self, path: str) -> bool: ...
