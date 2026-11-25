from __future__ import annotations

import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlparse

import httpx

from app.errors import StorageError

_MAX_BYTES = 20 * 1024 * 1024


class HttpImageFetcher:
    def __init__(
        self,
        client: httpx.Client,
        temp_dir: Path,
        allowed_hosts: set[str],
        max_bytes: int = _MAX_BYTES,
    ) -> None:
        self._client = client
        self._temp_dir = temp_dir
        self._allowed_hosts = {host.casefold() for host in allowed_hosts}
        self._max_bytes = max_bytes

    def fetch(self, url: str) -> Path:
        parsed = urlparse(url)
        hostname = (parsed.hostname or "").casefold()
        if parsed.scheme not in {"http", "https"} or hostname not in self._allowed_hosts:
            raise StorageError("不允许的图片地址")
        with self._client.stream("GET", url) as response:
            if response.status_code >= 400:
                raise StorageError(f"图片下载失败 ({response.status_code})")
            declared = response.headers.get("content-length")
            if declared is not None:
                try:
                    if int(declared) > self._max_bytes:
                        raise StorageError("图片超过大小限制")
                except ValueError:
                    pass
            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > self._max_bytes:
                    raise StorageError("图片超过大小限制")
                chunks.append(chunk)
        content = b"".join(chunks)
        if not content:
            raise StorageError("图片为空")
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
