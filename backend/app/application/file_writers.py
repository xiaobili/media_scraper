from __future__ import annotations

import os
import tempfile
from pathlib import Path

from app.adapters.storage.base import StorageBackend
from app.application.ports.image_fetcher import ImageFetcher


def upload_bytes(
    storage: StorageBackend,
    dst: str,
    content: bytes,
    *,
    overwrite: bool = False,
) -> None:
    descriptor, temp_name = tempfile.mkstemp(prefix="ms-nfo-", suffix=".tmp")
    temp = Path(temp_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        storage.upload(str(temp), dst, overwrite=overwrite)
    finally:
        temp.unlink(missing_ok=True)


def upload_image_file(
    image_fetcher: ImageFetcher,
    storage: StorageBackend,
    url: str,
    dst: str,
    *,
    overwrite: bool = False,
) -> None:
    temp = image_fetcher.fetch(url)
    try:
        storage.upload(str(temp), dst, overwrite=overwrite)
    finally:
        temp.unlink(missing_ok=True)
