from __future__ import annotations

import pytest

from app.domain.values.strm import (
    DEFAULT_STRM_WRITE_OPTIONS,
    StrmMirrorConfig,
    StrmWriteOptions,
    compact_strm_mirror_config,
    compact_strm_write_options,
    resolve_strm_mirror_config,
    resolve_strm_write_options,
    strm_write_options_payload,
)


def test_strm_write_options_defaults_and_compact() -> None:
    assert resolve_strm_write_options(None) == DEFAULT_STRM_WRITE_OPTIONS
    options = StrmWriteOptions(nfo=False, poster=True, fanart=True)
    assert compact_strm_write_options(options) == {"nfo": False, "fanart": True}
    assert strm_write_options_payload(options)["poster"] is True
    assert strm_write_options_payload(options)["thumb"] is False


def test_resolve_write_options_merges_defaults() -> None:
    options = resolve_strm_write_options({"nfo": False, "thumb": True})
    assert options.nfo is False
    assert options.poster is True
    assert options.fanart is False
    assert options.season_poster is False
    assert options.thumb is True


def test_mirror_config_round_trip() -> None:
    config = StrmMirrorConfig(
        mode="local_mirror",
        endpoint_id=3,
        root_path="/mirror/tv",
        write_options=StrmWriteOptions(poster=False),
    )
    stored = compact_strm_mirror_config(config)
    assert stored["mode"] == "local_mirror"
    assert stored["write_options"] == {
        "nfo": True,
        "poster": False,
        "fanart": False,
        "season_poster": False,
        "thumb": False,
    }
    assert resolve_strm_mirror_config(stored) == config


def test_empty_or_missing_config_is_none() -> None:
    assert resolve_strm_mirror_config(None) is None
    assert resolve_strm_mirror_config({}) is None
    assert compact_strm_mirror_config(None) == {}


def test_invalid_mirror_config_rejected() -> None:
    with pytest.raises(ValueError, match="mode"):
        resolve_strm_mirror_config({"mode": "other", "endpoint_id": 1, "root_path": "/x"})
    with pytest.raises(ValueError, match="endpoint_id"):
        resolve_strm_mirror_config(
            {"mode": "local_mirror", "endpoint_id": 0, "root_path": "/x"}
        )
    with pytest.raises(ValueError, match="root_path"):
        resolve_strm_mirror_config(
            {"mode": "local_mirror", "endpoint_id": 1, "root_path": "relative"}
        )
