from __future__ import annotations

import pytest

from app.domain.services.strm_url import build_play_url


def test_default_template_encodes_each_path_segment() -> None:
    url = build_play_url(
        base_url="http://nas:5244/",
        url_template=None,
        source_path="/云盘/剧 集/01#1?.mkv",
    )
    assert url == "http://nas:5244/d/%E4%BA%91%E7%9B%98/%E5%89%A7%20%E9%9B%86/01%231%3F.mkv"


def test_custom_template_and_rejects_unknown_placeholder() -> None:
    assert (
        build_play_url(
            base_url="https://media.example.com/openlist",
            url_template="{base}/d/{path}?download=1",
            source_path="/a/b.mkv",
        )
        == "https://media.example.com/openlist/d/a/b.mkv?download=1"
    )
    with pytest.raises(ValueError, match="未知占位符"):
        build_play_url(
            base_url="http://nas", url_template="{base}/{nope}", source_path="/a.mkv"
        )


def test_rejects_non_http_and_missing_path_placeholder() -> None:
    with pytest.raises(ValueError, match="http"):
        build_play_url(base_url="ftp://nas", url_template=None, source_path="/a.mkv")
    with pytest.raises(ValueError, match="必须包含"):
        build_play_url(
            base_url="http://nas", url_template="{base}/d", source_path="/a.mkv"
        )


def test_rejects_relative_source_path() -> None:
    with pytest.raises(ValueError, match="绝对路径"):
        build_play_url(base_url="http://nas", url_template=None, source_path="a.mkv")
