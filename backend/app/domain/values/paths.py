from __future__ import annotations

import unicodedata


def normalize_path(raw: str) -> str:
    """Normalize a POSIX path used by local and OpenList sources.

    Rejects relative paths, backslashes, NUL bytes, and parent traversal.
    """
    if not raw or "\x00" in raw or "\\" in raw:
        raise ValueError("路径包含非法字符")
    if not raw.startswith("/"):
        raise ValueError("路径必须是绝对路径")

    parts: list[str] = []
    for part in raw.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise ValueError("路径不得包含 '..'")
        parts.append(part)
    return "/" + "/".join(parts) if parts else "/"


def path_key(raw: str) -> str:
    return unicodedata.normalize("NFC", normalize_path(raw)).casefold()


def path_identity(raw: str) -> str:
    """NFC-normalized absolute path, preserving case, for same-file checks."""
    return unicodedata.normalize("NFC", normalize_path(raw))


def title_key(raw: str) -> str:
    return unicodedata.normalize("NFC", raw).casefold().strip()


def is_within(root: str, path: str) -> bool:
    root_norm = normalize_path(root)
    path_norm = normalize_path(path)
    if root_norm == "/":
        return True
    return path_norm == root_norm or path_norm.startswith(root_norm + "/")


def overlaps(first: str, second: str) -> bool:
    return is_within(first, second) or is_within(second, first)
