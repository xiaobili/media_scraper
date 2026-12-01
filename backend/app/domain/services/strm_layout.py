from __future__ import annotations

import unicodedata
from pathlib import PurePosixPath


def _normalize(path: str) -> str:
    normalized = unicodedata.normalize("NFC", path).replace("\\", "/")
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts):
        raise ValueError("路径不能包含 ..")
    return "/" + "/".join(parts)


def relative_inside(root: str, path: str) -> str:
    normalized_root = _normalize(root)
    normalized_path = _normalize(path)
    if normalized_path == normalized_root:
        raise ValueError("路径必须是根路径下的文件")
    prefix = normalized_root.rstrip("/") + "/"
    if not normalized_path.startswith(prefix):
        raise ValueError("路径超出根路径")
    return normalized_path[len(prefix) :]


def strm_dst(mirror_root: str, library_root: str, source_path: str) -> str:
    relative = relative_inside(library_root, source_path)
    mirrored = PurePosixPath(relative).with_suffix(".strm")
    return str(PurePosixPath(_normalize(mirror_root)) / mirrored)


def series_folder_dst(
    mirror_root: str, library_root: str, series_folder: str
) -> str | None:
    if _normalize(series_folder) == _normalize(library_root):
        return None
    relative = relative_inside(library_root, series_folder)
    return str(PurePosixPath(_normalize(mirror_root)) / relative)
