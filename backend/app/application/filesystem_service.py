from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from app.adapters.storage.base import StorageEntry
from app.domain.values.paths import normalize_path
from app.errors import ValidationError


class FilesystemService:
    """Read-only directory listing for the server filesystem.

    Only configured roots are browsable; entries are limited to immediate
    children, symlinks are skipped, and no write operation is exposed.
    """

    def __init__(self, roots: Iterable[str]) -> None:
        resolved = [Path(root).resolve() for root in roots if root.strip()]
        self._roots = resolved or [Path("/").resolve()]

    def browse(self, path: str | None = None, *, dirs_only: bool = True) -> list[StorageEntry]:
        try:
            target = Path(normalize_path(path or "/")).resolve()
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        if not any(target == root or root in target.parents for root in self._roots):
            raise ValidationError("浏览路径不在允许的目录范围内")
        if not target.is_dir():
            raise ValidationError("浏览路径不存在或不是目录")

        entries: list[StorageEntry] = []
        for child in sorted(
            target.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower())
        ):
            if child.is_symlink():
                continue
            try:
                is_dir = child.is_dir()
                stat = child.stat()
            except OSError:
                continue
            if dirs_only and not is_dir:
                continue
            entries.append(
                StorageEntry(
                    path=child.as_posix(),
                    relative_path=child.relative_to(target).as_posix(),
                    name=child.name,
                    size_bytes=0 if is_dir else stat.st_size,
                    mtime_ms=stat.st_mtime_ns // 1_000_000,
                    ext="" if is_dir else child.suffix.lower(),
                    is_dir=is_dir,
                )
            )
        return entries
