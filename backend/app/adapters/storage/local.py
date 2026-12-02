from __future__ import annotations

import os
import shutil
import uuid
from collections.abc import Iterator
from pathlib import Path

from app.adapters.storage.base import StorageEntry
from app.domain.values.paths import normalize_path
from app.errors import StorageError


class LocalStorage:
    def __init__(self, base_path: str) -> None:
        self._base = Path(normalize_path(base_path)).resolve()
        if not self._base.exists() or not self._base.is_dir():
            raise StorageError("本地基础目录不存在或不是目录")

    @property
    def base_path(self) -> str:
        return self._base.as_posix()

    def _safe(self, path: str) -> Path:
        resolved = Path(normalize_path(path)).resolve()
        if resolved != self._base and self._base not in resolved.parents:
            raise StorageError("路径超出本地基础目录")
        return resolved

    def list_files(
        self, start: str | None = None, *, refresh: bool = False
    ) -> Iterator[StorageEntry]:
        start_path = self._safe(start) if start else self._base
        if not start_path.exists() or not start_path.is_dir():
            raise StorageError("扫描路径不存在或不是目录")
        for root, dirs, files in os.walk(start_path, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not (Path(root) / d).is_symlink())
            for name in sorted(files):
                path = Path(root) / name
                if path.is_symlink() or not path.is_file():
                    continue
                try:
                    stat = path.stat()
                except OSError:
                    continue
                relative = path.relative_to(self._base).as_posix()
                yield StorageEntry(
                    path=path.as_posix(),
                    relative_path=relative,
                    name=name,
                    size_bytes=stat.st_size,
                    mtime_ms=stat.st_mtime_ns // 1_000_000,
                    ext=path.suffix.lower(),
                )

    def list_dir(self, path: str) -> list[StorageEntry]:
        target = self._safe(path)
        if not target.exists() or not target.is_dir():
            raise StorageError("目录不存在或不是目录")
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
            entries.append(
                StorageEntry(
                    path=child.as_posix(),
                    relative_path=child.relative_to(self._base).as_posix(),
                    name=child.name,
                    size_bytes=0 if is_dir else stat.st_size,
                    mtime_ms=stat.st_mtime_ns // 1_000_000,
                    ext="" if is_dir else child.suffix.lower(),
                    is_dir=is_dir,
                )
            )
        return entries

    def exists(self, path: str) -> bool:
        try:
            return self._safe(path).exists()
        except StorageError:
            return False

    def stat(self, path: str) -> StorageEntry:
        target = self._safe(path)
        if not target.is_file():
            raise StorageError("目标不是文件")
        stat = target.stat()
        return StorageEntry(
            path=target.as_posix(),
            relative_path=target.relative_to(self._base).as_posix(),
            name=target.name,
            size_bytes=stat.st_size,
            mtime_ms=stat.st_mtime_ns // 1_000_000,
            ext=target.suffix.lower(),
        )

    def mkdir(self, path: str, exist_ok: bool = False) -> bool:
        target = self._safe(path)
        if target.exists():
            if exist_ok and target.is_dir():
                return False
            raise FileExistsError(path)
        target.mkdir(parents=True, exist_ok=exist_ok)
        return True

    def rename(self, src: str, dst: str, overwrite: bool = False) -> bool:
        source = self._safe(src)
        target = self._safe(dst)
        if not source.exists():
            raise FileNotFoundError(src)
        target.parent.mkdir(parents=True, exist_ok=True)
        if overwrite:
            os.replace(source, target)
            return False
        try:
            # link+unlink is atomic and never replaces an existing target.
            os.link(source, target)
        except FileExistsError:
            raise
        except OSError as exc:
            raise StorageError(
                "目标位置不支持原子无覆盖移动，已拒绝以避免数据丢失"
            ) from exc
        source.unlink()
        return True

    def move(self, src: str, dst_dir: str, overwrite: bool = False) -> bool:
        source = self._safe(src)
        target_dir = self._safe(dst_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        return self.rename(source.as_posix(), (target_dir / source.name).as_posix(), overwrite)

    def upload(self, local_path: str, dst: str, overwrite: bool = False) -> bool:
        source = Path(local_path)
        target = self._safe(dst)
        if target.exists() and not overwrite:
            raise FileExistsError(dst)
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(f".{target.name}.tmp-{uuid.uuid4().hex}")
        try:
            with source.open("rb") as read_handle, temp.open("wb") as write_handle:
                shutil.copyfileobj(read_handle, write_handle)
                write_handle.flush()
                os.fsync(write_handle.fileno())
            if overwrite:
                os.replace(temp, target)
            else:
                try:
                    # link+unlink is atomic and never replaces an existing target.
                    os.link(temp, target)
                except FileExistsError:
                    raise
                except OSError as exc:
                    raise StorageError(
                        "目标位置不支持原子无覆盖写入，已拒绝以避免数据丢失"
                    ) from exc
                temp.unlink()
        finally:
            if temp.exists():
                temp.unlink(missing_ok=True)
        return True

    def delete(self, path: str) -> None:
        target = self._safe(path)
        if target.is_dir():
            target.rmdir()
        else:
            target.unlink()

    def is_dir_empty(self, path: str) -> bool:
        target = self._safe(path)
        if not target.is_dir():
            return True
        return not any(target.iterdir())
