from __future__ import annotations

import fnmatch
from dataclasses import dataclass

DEFAULT_VIDEO_EXTENSIONS = frozenset(
    {".mkv", ".mp4", ".avi", ".ts", ".m2ts", ".wmv", ".mov", ".flv", ".webm"}
)
DEFAULT_DIRS = frozenset({"@eadir", "#recycle", "$recycle.bin", "system volume information"})
DEFAULT_KEYWORDS = ("sample", "trailer", "预告")
DEFAULT_MIN_SIZE_BYTES = 50 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class ExclusionRules:
    extensions: frozenset[str]
    dirs: frozenset[str]
    keywords: tuple[str, ...]
    globs: tuple[str, ...]
    min_size_bytes: int

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> ExclusionRules:
        extensions = (
            frozenset(str(item).lower() for item in value["extensions"])
            if "extensions" in value and isinstance(value["extensions"], list)
            else DEFAULT_VIDEO_EXTENSIONS
        )
        dirs = (
            frozenset(str(item).casefold() for item in value["dirs"])
            if "dirs" in value and isinstance(value["dirs"], list)
            else DEFAULT_DIRS
        )
        keywords = (
            tuple(str(item).casefold() for item in value["keywords"])
            if "keywords" in value and isinstance(value["keywords"], list)
            else DEFAULT_KEYWORDS
        )
        globs = (
            tuple(str(item) for item in value["globs"])
            if "globs" in value and isinstance(value["globs"], list)
            else ()
        )
        min_size = value.get("min_size_bytes", DEFAULT_MIN_SIZE_BYTES)
        return cls(
            extensions=extensions,
            dirs=dirs,
            keywords=keywords,
            globs=globs,
            min_size_bytes=int(min_size) if isinstance(min_size, int) else DEFAULT_MIN_SIZE_BYTES,
        )

    def is_video(self, name: str) -> bool:
        suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        return suffix in self.extensions

    def allows(self, relative_path: str, name: str, size_bytes: int) -> bool:
        return self.explain(relative_path, name, size_bytes) is None

    def explain(
        self, relative_path: str, name: str, size_bytes: int
    ) -> str | None:
        """Return the first exclusion reason, or None when the file is allowed."""
        if not self.is_video(name):
            return "不是视频扩展名"
        if size_bytes < self.min_size_bytes:
            return f"文件小于最小大小 {self.min_size_bytes} 字节"

        parts = relative_path.replace("\\", "/").split("/")
        if any(part.startswith(".") for part in parts if part not in ("", ".")):
            return "位于隐藏目录或文件"
        for part in parts:
            if part.casefold() in self.dirs:
                return f"目录被排除: {part}"

        lowered_name = name.casefold()
        for keyword in self.keywords:
            if keyword in lowered_name:
                return f"文件名包含排除关键字: {keyword}"
        for pattern in self.globs:
            if fnmatch.fnmatch(relative_path, pattern) or fnmatch.fnmatch(name, pattern):
                return f"匹配排除通配符: {pattern}"
        return None
