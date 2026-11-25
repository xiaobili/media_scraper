from __future__ import annotations

from app.domain.services.template_renderer import (
    choose_template,
    render_template,
    truncate_utf8,
)
from app.domain.values.media_type import MediaType
from app.domain.values.template import TemplateContext


def context(**overrides: object) -> TemplateContext:
    values: dict[str, object] = {
        "title": "Show",
        "year": 2008,
        "season": 1,
        "episode": 1,
        "episode_end": 1,
        "episode_title": "Pilot",
        "ext": ".mkv",
    }
    values.update(overrides)
    return TemplateContext(**values)


def test_default_in_place_rename() -> None:
    template = choose_template({}, "rename_in_place", MediaType.TV, multi_episode=False)

    assert render_template(template, context()) == "Show - S01E01 - Pilot.mkv"


def test_empty_episode_title_collapses_separator() -> None:
    template = choose_template({}, "rename_in_place", MediaType.TV, multi_episode=False)

    assert (
        render_template(template, context(episode_title=None))
        == "Show - S01E01.mkv"
    )


def test_missing_year_collapses_empty_parentheses() -> None:
    template = choose_template({}, "archive", MediaType.TV, multi_episode=False)

    rendered = render_template(template, context(year=None))

    assert rendered == "Show/Season 01/Show - S01E01 - Pilot.mkv"


def test_multi_episode_template() -> None:
    template = choose_template({}, "archive", MediaType.TV, multi_episode=True)

    rendered = render_template(template, context(episode=1, episode_end=2))

    assert rendered == "Show (2008)/Season 01/Show - S01E01-E02 - Pilot.mkv"


def test_illegal_characters_are_removed_per_segment() -> None:
    rendered = render_template(
        "{title}/{title}{ext}",
        context(title='Bad/Name:?*"<>|'),
    )

    assert rendered == "Bad Name/Bad Name.mkv"


def test_zero_padding_and_custom_template() -> None:
    rendered = render_template(
        "{title}.S{season:02}E{episode:03}{ext}",
        context(season=2, episode=7),
    )

    assert rendered == "Show.S02E007.mkv"


def test_truncate_utf8_does_not_split_characters() -> None:
    value = truncate_utf8("剧集" * 100, 7)

    assert len(value.encode("utf-8")) <= 7
    assert value
    assert value.encode("utf-8").decode("utf-8") == value
