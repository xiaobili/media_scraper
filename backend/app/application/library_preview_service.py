from __future__ import annotations

import re

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.storage.factory import StorageFactory
from app.application.dto import (
    ExclusionSample,
    ExclusionsPreviewResult,
    TemplatePreviewResult,
)
from app.domain.models.library import Library
from app.domain.services.exclusions import ExclusionRules
from app.domain.services.template_renderer import choose_template, render_template
from app.domain.values.media_type import MediaType
from app.domain.values.template import TemplateContext
from app.errors import NotFound, ValidationError

_ALLOWED_VARIABLES = {
    "title",
    "original_title",
    "year",
    "season",
    "episode",
    "episode_end",
    "episode_title",
    "quality",
    "source",
    "group",
    "ext",
}
_PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)(?::\d+)?\}")
_MAX_SAMPLES = 20


class LibraryPreviewService:
    def __init__(
        self,
        libraries: LibraryRepository,
        sources: SourceEndpointRepository,
        storage_factory: StorageFactory,
    ) -> None:
        self._libraries = libraries
        self._sources = sources
        self._storage_factory = storage_factory

    def preview_template(
        self,
        library_id: int,
        *,
        mode: str,
        media_type: str | None,
        template: str | None,
        context: dict[str, object],
    ) -> TemplatePreviewResult:
        library = self._get_library(library_id)
        try:
            media_type_value = MediaType(media_type or str(library.media_type))
        except ValueError as exc:
            raise ValidationError("未知的媒体类型") from exc

        values = _TemplateValues.from_dict(context)
        multi_episode = (
            values.episode is not None
            and values.episode_end is not None
            and values.episode_end > values.episode
        )
        selected = template if template is not None else choose_template(
            library.templates,
            mode,
            media_type_value,
            multi_episode=multi_episode,
        )
        warnings: list[str] = []
        error: str | None = None
        valid = True

        unknown = sorted(set(_PLACEHOLDER_RE.findall(selected)) - _ALLOWED_VARIABLES)
        if unknown:
            valid = False
            error = "模板包含未知变量: " + ", ".join(unknown)
            warnings.append("未知变量会被渲染为空: " + ", ".join(unknown))

        rendered = render_template(
            selected,
            TemplateContext(
                title=values.title or "示例剧集",
                original_title=values.original_title,
                year=values.year,
                season=values.season,
                episode=values.episode,
                episode_end=values.episode_end,
                episode_title=values.episode_title,
                quality=values.quality,
                source=values.source,
                group=values.group,
                ext=values.ext or ".mkv",
            ),
        )

        if not rendered:
            valid = False
            error = "模板渲染结果为空"
        if mode == "rename_in_place" and "/" in rendered:
            valid = False
            error = "原地重命名模板不能包含目录分隔符"
        if multi_episode and "{episode_end" not in selected:
            warnings.append(
                "多集单元模板未包含 {episode_end}，结束集号可能丢失"
            )

        empty_variables = [
            name
            for name in dict.fromkeys(_PLACEHOLDER_RE.findall(selected))
            if name in _ALLOWED_VARIABLES
            and name != "ext"
            and not getattr(values, name)
        ]
        for name in empty_variables:
            warnings.append(f"变量 {{{name}}} 为空，相关片段会被折叠")

        return TemplatePreviewResult(
            rendered=rendered,
            valid=valid,
            error=error,
            warnings=tuple(dict.fromkeys(warnings)),
        )

    def preview_exclusions(
        self,
        library_id: int,
        *,
        exclusions: dict[str, object] | None,
        limit: int,
    ) -> ExclusionsPreviewResult:
        library = self._get_library(library_id)
        source = self._sources.get(library.endpoint_id)
        if source is None:
            raise NotFound("媒体源端点不存在")
        rules = ExclusionRules.from_dict(
            exclusions if exclusions is not None else library.exclusions
        )
        storage = self._storage_factory.for_source(source)
        root = library.root_path.rstrip("/") or "/"

        scanned = 0
        allowed = 0
        excluded = 0
        truncated = False
        samples: list[ExclusionSample] = []
        for index, entry in enumerate(storage.list_files(library.root_path)):
            if index >= limit:
                truncated = True
                break
            relative = _relative_to_root(entry.path, entry.relative_path, entry.name, root)
            reason = rules.explain(relative, entry.name, entry.size_bytes)
            is_allowed = reason is None
            scanned += 1
            if is_allowed:
                allowed += 1
            else:
                excluded += 1
            if len(samples) < _MAX_SAMPLES:
                samples.append(
                    ExclusionSample(
                        path=entry.path,
                        relative_path=relative,
                        allowed=is_allowed,
                        reason=reason,
                    )
                )
        return ExclusionsPreviewResult(
            scanned=scanned,
            allowed=allowed,
            excluded=excluded,
            truncated=truncated,
            samples=tuple(samples),
        )

    def _get_library(self, library_id: int) -> Library:
        library = self._libraries.get(library_id)
        if library is None:
            raise NotFound("媒体库不存在")
        return library


class _TemplateValues:
    def __init__(
        self,
        *,
        title: str | None,
        original_title: str | None,
        year: int | None,
        season: int | None,
        episode: int | None,
        episode_end: int | None,
        episode_title: str | None,
        quality: str | None,
        source: str | None,
        group: str | None,
        ext: str | None,
    ) -> None:
        self.title = title
        self.original_title = original_title
        self.year = year
        self.season = season
        self.episode = episode
        self.episode_end = episode_end
        self.episode_title = episode_title
        self.quality = quality
        self.source = source
        self.group = group
        self.ext = ext

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> _TemplateValues:
        return cls(
            title=_text(value.get("title")),
            original_title=_text(value.get("original_title")),
            year=_int(value.get("year")),
            season=_int(value.get("season")),
            episode=_int(value.get("episode")),
            episode_end=_int(value.get("episode_end")),
            episode_title=_text(value.get("episode_title")),
            quality=_text(value.get("quality")),
            source=_text(value.get("source")),
            group=_text(value.get("group")),
            ext=_text(value.get("ext")),
        )


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _relative_to_root(
    path: str, storage_relative: str, name: str, root: str
) -> str:
    if path == root:
        return name
    if path.startswith(root + "/"):
        return path[len(root) + 1 :]
    return storage_relative
