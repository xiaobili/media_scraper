from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import respx

from app.adapters.images import HttpImageFetcher
from app.errors import StorageError


@respx.mock
def test_fetch_valid_jpeg(tmp_path: Path) -> None:
    payload = b"\xff\xd8\xff\xe0" + b"jpeg-data"
    respx.get("https://example.com/poster.jpg").mock(
        return_value=httpx.Response(200, content=payload)
    )

    with httpx.Client() as client:
        path = HttpImageFetcher(client, tmp_path).fetch("https://example.com/poster.jpg")

    assert path.read_bytes() == payload


@respx.mock
def test_fetch_rejects_non_image(tmp_path: Path) -> None:
    respx.get("https://example.com/not-image.jpg").mock(
        return_value=httpx.Response(200, content=b"<html>nope</html>")
    )

    with httpx.Client() as client, pytest.raises(StorageError):
        HttpImageFetcher(client, tmp_path).fetch("https://example.com/not-image.jpg")
