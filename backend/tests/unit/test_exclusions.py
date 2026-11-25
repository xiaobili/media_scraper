from __future__ import annotations

from app.domain.services.exclusions import ExclusionRules

BIG = 100 * 1024 * 1024


def test_default_rules_accept_normal_video() -> None:
    rules = ExclusionRules.from_dict({})

    assert rules.is_video("Show.S01E01.mkv")
    assert rules.allows("Show.S01E01.mkv", "Show.S01E01.mkv", BIG)


def test_default_rules_reject_sample_small_text_and_hidden() -> None:
    rules = ExclusionRules.from_dict({})

    assert not rules.allows("Show.sample.mkv", "Show.sample.mkv", BIG)
    assert not rules.allows("Show.S01E01.txt", "Show.S01E01.txt", BIG)
    assert not rules.allows(".hidden/Show.mkv", "Show.mkv", BIG)
    assert not rules.allows("Show.S01E01.mkv", "Show.S01E01.mkv", 1024)


def test_custom_rules_override_defaults() -> None:
    rules = ExclusionRules.from_dict(
        {"extensions": [".mp4"], "min_size_bytes": 0, "keywords": ["trailer"]}
    )

    assert rules.allows("Show.S01E01.mp4", "Show.S01E01.mp4", 1)
    assert not rules.allows("Show.S01E01.mkv", "Show.S01E01.mkv", BIG)
    assert not rules.allows("Show.trailer.mp4", "Show.trailer.mp4", 1)
    assert rules.allows("Show.sample.mp4", "Show.sample.mp4", 1)


def test_glob_and_directory_rules() -> None:
    rules = ExclusionRules.from_dict(
        {"min_size_bytes": 0, "globs": ["*/Extras/*"], "dirs": ["extras"]}
    )

    assert not rules.allows("Show/Extras/feature.mkv", "feature.mkv", 1)
    assert not rules.allows("Show/Extras/feature.mkv", "feature.mkv", 1)


def test_explain_reports_the_first_matching_reason() -> None:
    rules = ExclusionRules.from_dict({})

    assert rules.explain("Show.S01E01.mkv", "Show.S01E01.mkv", BIG) is None
    assert "扩展名" in (rules.explain("Show.txt", "Show.txt", BIG) or "")
    assert "最小大小" in (
        rules.explain("Show.S01E01.mkv", "Show.S01E01.mkv", 1024) or ""
    )
    assert "隐藏" in (
        rules.explain(".hidden/Show.mkv", "Show.mkv", BIG) or ""
    )
    assert "关键字" in (
        rules.explain("Show.sample.mkv", "Show.sample.mkv", BIG) or ""
    )

    by_dir = ExclusionRules.from_dict({"min_size_bytes": 0, "dirs": ["extras"]})
    assert "目录" in (
        by_dir.explain("Show/Extras/feature.mkv", "feature.mkv", 1) or ""
    )

    by_glob = ExclusionRules.from_dict(
        {"min_size_bytes": 0, "globs": ["*/Extras/*"]}
    )
    assert "通配符" in (
        by_glob.explain("Show/Extras/feature.mkv", "feature.mkv", 1) or ""
    )
