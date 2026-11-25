from __future__ import annotations

import re

from app.domain.values.media_type import MediaType
from app.domain.values.template import (
    DEFAULT_TEMPLATES,
    MULTI_EPISODE_TEMPLATES,
    TemplateContext,
)

_PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)(?::(\d+))?\}")
_ILLEGAL_RE = re.compile(r"[\\:*?\"<>|]")
_SPACE_RE = re.compile(r"\s+")
MAX_SEGMENT_BYTES = 255


def choose_template(
    templates: dict[str, object],
    mode: str,
    media_type: MediaType,
    *,
    multi_episode: bool,
) -> str:
    if media_type == MediaType.MOVIE:
        return _lookup(templates, mode, "movie", DEFAULT_TEMPLATES[mode]["movie"])
    if multi_episode and mode in MULTI_EPISODE_TEMPLATES:
        default = MULTI_EPISODE_TEMPLATES[mode]
        return _lookup(templates, mode, str(media_type), default)
    return _lookup(
        templates,
        mode,
        str(media_type),
        DEFAULT_TEMPLATES[mode][str(media_type)],
    )


def _lookup(templates: dict[str, object], mode: str, key: str, default: str) -> str:
    mode_value = templates.get(mode)
    if isinstance(mode_value, dict):
        value = mode_value.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return default


def render_template(template: str, context: TemplateContext) -> str:
    values: dict[str, str] = {
        "title": context.title,
        "original_title": context.original_title or "",
        "year": str(context.year) if context.year is not None else "",
        "season": _number(context.season),
        "episode": _number(context.episode),
        "episode_end": _number(context.episode_end),
        "episode_title": context.episode_title or "",
        "quality": context.quality or "",
        "source": context.source or "",
        "group": context.group or "",
        "ext": context.ext,
    }

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        value = values.get(key)
        if value is None:
            return ""
        if key != "ext":
            value = value.replace("/", " ").replace("\\", " ")
        width = match.group(2)
        if width and value.isdigit():
            return value.zfill(int(width))
        return value

    rendered = _PLACEHOLDER_RE.sub(replace, template)
    rendered = _cleanup(rendered)
    return _sanitize_path(rendered)


def _number(value: int | None) -> str:
    return str(value) if value is not None else ""


def _cleanup(value: str) -> str:
    text = _SPACE_RE.sub(" ", value)
    text = re.sub(r"\s*-\s*-\s*", " - ", text)
    text = re.sub(r"\s+-\s+(?=\.)", "", text)
    text = re.sub(r"\s*-\s*$", "", text)
    text = re.sub(r"^\s*-\s*", "", text)
    text = re.sub(r"\(\s*\)", "", text)
    text = re.sub(r"\[\s*\]", "", text)
    text = re.sub(r"\s+\.", ".", text)
    text = re.sub(r"\s*/\s*", "/", text)
    text = re.sub(r"/{2,}", "/", text)
    text = _SPACE_RE.sub(" ", text)
    return text.strip(" /")


def _sanitize_path(value: str) -> str:
    segments: list[str] = []
    for segment in value.split("/"):
        cleaned = _ILLEGAL_RE.sub(" ", segment)
        cleaned = re.sub(r"\s+\.", ".", cleaned)
        cleaned = _SPACE_RE.sub(" ", cleaned).strip(" .")
        if cleaned:
            segments.append(truncate_utf8(cleaned, MAX_SEGMENT_BYTES))
    return "/".join(segments)


def truncate_utf8(value: str, max_bytes: int) -> str:
    encoded = value.encode("utf-8")
    if len(encoded) <= max_bytes:
        return value
    truncated = encoded[:max_bytes]
    while truncated:
        try:
            return truncated.decode("utf-8")
        except UnicodeDecodeError:
            truncated = truncated[:-1]
    return ""
