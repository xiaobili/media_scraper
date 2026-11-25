from __future__ import annotations

import re

_SPECIAL_DIRS = {"specials", "special", "特别篇", "sp", "ova"}
_SEASON_DIR_RE = re.compile(r"(?i)^season[ ._-]*(\d{1,2})$")
_SHORT_SEASON_DIR_RE = re.compile(r"(?i)^s(\d{1,2})$")
_CN_SEASON_DIR_RE = re.compile(r"^第\s*(\d{1,2}|[一二三四五六七八九十]+)\s*季$")


def season_number_from_dir(name: str) -> int | None:
    for pattern in (_SEASON_DIR_RE, _SHORT_SEASON_DIR_RE):
        match = pattern.match(name)
        if match:
            return int(match.group(1))
    match = _CN_SEASON_DIR_RE.match(name)
    if match:
        return _chinese_number(match.group(1))
    return None


def series_relative_folder(relative_path: str) -> tuple[str, bool]:
    """Return (series folder relative to library root, is_special)."""
    parts = relative_path.replace("\\", "/").split("/")
    directories = [part for part in parts[:-1] if part not in ("", ".")]
    special = False
    while directories and directories[-1].casefold() in _SPECIAL_DIRS:
        special = True
        directories.pop()
    if directories and season_number_from_dir(directories[-1]) is not None:
        directories.pop()
    return ("/".join(directories) if directories else "."), special


def _chinese_number(value: str) -> int | None:
    if value.isdigit():
        return int(value)
    digits = {
        "一": 1,
        "二": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
    }
    if value == "十":
        return 10
    if "十" in value:
        left, _, right = value.partition("十")
        tens = digits.get(left, 1) if left else 1
        ones = digits.get(right, 0) if right else 0
        return tens * 10 + ones
    return digits.get(value)
