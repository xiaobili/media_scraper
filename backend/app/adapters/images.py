from __future__ import annotations

import tempfile
import uuid
from pathlib import Path

import httpx

from app.errors import StorageError

_MAX_BYTES = 20 * 1024 * 1024


class HttpImageFetcher:
    def __init__(
        self,
        client: httpx.Client,
        temp_dir: Path,
        max_bytes: int = _MAX_BYTES,
    ) -> None:
        self._client = client
        self._temp_dir = temp_dir
        self._max_bytes = max_bytes

    def fetch(self, url: str) -> Path:
        response = self._client.get(url)
        if response.status_code >= 400:
            raise StorageError(f"图片下载失败 ({response.status_code})")
        content = response.content
        if not content or len(content) > self._max_bytes:
            raise StorageError("图片为空或超过大小限制")
        if not _is_image(content):
            raise StorageError("下载内容不是 JPEG/PNG 图片")
        self._temp_dir.mkdir(parents=True, exist_ok=True)
        path = self._temp_dir / f"image-{uuid.uuid4().hex}"
        path.write_bytes(content)
        return path


def _is_image(content: bytes) -> bool:
    return content.startswith(b"\xff\xd8\xff") or content.startswith(b"\x89PNG\r\n\x1a\n")


def default_temp_dir() -> Path:
    return Path(tempfile.gettempdir()) / "media-scraper-images"
