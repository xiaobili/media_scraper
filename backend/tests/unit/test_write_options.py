from app.domain.values.write_options import (
    DEFAULT_WRITE_OPTIONS,
    WriteOptions,
    compact_write_options,
    resolve_write_options,
    write_options_payload,
)


def test_empty_write_options_enable_everything() -> None:
    assert resolve_write_options({}) == WriteOptions()
    assert resolve_write_options(None) == DEFAULT_WRITE_OPTIONS


def test_partial_write_options_merge_with_defaults() -> None:
    options = resolve_write_options(
        {"nfo": False, "images": {"enabled": False, "poster": False}}
    )
    assert options == WriteOptions(nfo=False, images_enabled=False, poster=False)


def test_unknown_and_non_boolean_values_are_ignored() -> None:
    options = resolve_write_options(
        {"nfo": "no", "bogus": False, "images": {"thumb": 0}}
    )
    assert options == DEFAULT_WRITE_OPTIONS


def test_compact_writes_only_non_default_values() -> None:
    assert compact_write_options(WriteOptions()) == {}
    assert compact_write_options(WriteOptions(nfo=False, poster=False)) == {
        "nfo": False,
        "images": {"poster": False},
    }
    assert compact_write_options(WriteOptions(images_enabled=False, thumb=False)) == {
        "images": {"enabled": False, "thumb": False},
    }


def test_payload_is_the_full_resolved_structure() -> None:
    assert write_options_payload(WriteOptions(nfo=False)) == {
        "nfo": False,
        "images": {
            "enabled": True,
            "poster": True,
            "fanart": True,
            "season_poster": True,
            "thumb": True,
        },
    }
