from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.domain.models.media_file import MediaFile
from app.domain.models.series import Series
from app.domain.models.strm_artifact import StrmArtifact
from app.domain.services.strm_planner import StrmArtifactSpec
from app.domain.values.paths import path_key
from app.domain.values.strm import StrmWriteOptions


@dataclass(frozen=True, slots=True)
class StrmActualFile:
    path: str
    size_bytes: int
    mtime_ms: int


@dataclass(frozen=True, slots=True)
class StrmChange:
    kind: str
    change: str
    dst_path: str
    source_path: str | None
    media_file_id: int
    content_text: str | None = None
    source_url: str | None = None
    previous_content: str | None = None
    previous_sha256: str | None = None
    previous_size_bytes: int | None = None
    previous_mtime_ms: int | None = None
    reason: str | None = None


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def plan_changes(
    *,
    expected: list[StrmArtifactSpec],
    registered: list[StrmArtifact],
    actual: dict[str, StrmActualFile],
    media_files_by_path: dict[str, MediaFile],
    series_by_id: dict[int, Series],
    eligible_series_ids: set[int],
    active_series_ids: set[int],
    representative_media_file_by_series: dict[int, int],
    write_options: StrmWriteOptions,
    force_delete: bool = False,
    scoped_series_ids: set[int] | None = None,
) -> list[StrmChange]:
    registry_by_key = {
        path_key(artifact.dst_path): artifact
        for artifact in registered
        if artifact.state == "active"
    }
    matched: set[int] = set()
    changes: list[StrmChange] = []

    for spec in expected:
        key = path_key(spec.dst_path)
        artifact = registry_by_key.get(key)
        actual_file = actual.get(key)
        if artifact is not None:
            matched.add(artifact.id)
            if actual_file is None:
                changes.append(_create(spec))
                continue
            if _drifted(artifact, actual_file):
                changes.append(_conflict(spec, "文件已被外部修改，跳过"))
                continue
            if (
                spec.kind == "strm"
                and spec.content_text is not None
                and text_sha256(spec.content_text) != artifact.content_sha256
            ):
                changes.append(_update(spec, artifact))
            # NFO and images are create-only; no automatic updates.
            continue
        if actual_file is not None:
            changes.append(_conflict(spec, "目标已存在且非本工具管理，跳过"))
        else:
            changes.append(_create(spec))

    for artifact in registered:
        if artifact.state != "active" or artifact.id in matched:
            continue
        if scoped_series_ids is not None and (
            artifact.series_id is None
            or artifact.series_id not in scoped_series_ids
        ):
            continue  # out of scope: the subset plan must not touch it
        owner_series = artifact.series_id
        source = (
            media_files_by_path.get(path_key(artifact.source_path))
            if artifact.source_path is not None
            else None
        )
        if not force_delete:
            if owner_series is not None:
                if owner_series not in active_series_ids:
                    pass  # series has no active files: delete
                elif owner_series not in eligible_series_ids:
                    continue  # unmatched series: keep
            elif source is not None and source.index_state == "active":
                continue  # active non-series source: keep
        media_file_id = _owner_media_file(
            artifact,
            source,
            representative_media_file_by_series,
        )
        if media_file_id is None:
            continue
        actual_file = actual.get(path_key(artifact.dst_path))
        if actual_file is not None and _drifted(artifact, actual_file):
            changes.append(
                _conflict_artifact(artifact, media_file_id, "文件已被外部修改，跳过")
            )
            continue
        changes.append(_delete(artifact, media_file_id))

    return changes


def _drifted(artifact: StrmArtifact, actual: StrmActualFile) -> bool:
    if artifact.size_bytes is not None and artifact.size_bytes != actual.size_bytes:
        return True
    return artifact.mtime_ms is not None and artifact.mtime_ms != actual.mtime_ms


def _create(spec: StrmArtifactSpec) -> StrmChange:
    return StrmChange(
        kind=spec.kind,
        change="create",
        dst_path=spec.dst_path,
        source_path=spec.source_path,
        media_file_id=spec.media_file_id,
        content_text=spec.content_text,
        source_url=spec.source_url,
    )


def _update(spec: StrmArtifactSpec, artifact: StrmArtifact) -> StrmChange:
    return StrmChange(
        kind=spec.kind,
        change="update",
        dst_path=spec.dst_path,
        source_path=spec.source_path,
        media_file_id=spec.media_file_id,
        content_text=spec.content_text,
        source_url=spec.source_url,
        previous_content=artifact.content_text,
        previous_sha256=artifact.content_sha256,
        previous_size_bytes=artifact.size_bytes,
        previous_mtime_ms=artifact.mtime_ms,
    )


def _delete(artifact: StrmArtifact, media_file_id: int) -> StrmChange:
    return StrmChange(
        kind=artifact.kind,
        change="delete",
        dst_path=artifact.dst_path,
        source_path=artifact.source_path,
        media_file_id=media_file_id,
        content_text=artifact.content_text,
        source_url=artifact.source_url,
        previous_content=artifact.content_text,
        previous_sha256=artifact.content_sha256,
        previous_size_bytes=artifact.size_bytes,
        previous_mtime_ms=artifact.mtime_ms,
    )


def _conflict(spec: StrmArtifactSpec, reason: str) -> StrmChange:
    return StrmChange(
        kind=spec.kind,
        change="conflict",
        dst_path=spec.dst_path,
        source_path=spec.source_path,
        media_file_id=spec.media_file_id,
        content_text=spec.content_text,
        source_url=spec.source_url,
        reason=reason,
    )


def _conflict_artifact(
    artifact: StrmArtifact, media_file_id: int, reason: str
) -> StrmChange:
    return StrmChange(
        kind=artifact.kind,
        change="conflict",
        dst_path=artifact.dst_path,
        source_path=artifact.source_path,
        media_file_id=media_file_id,
        content_text=artifact.content_text,
        source_url=artifact.source_url,
        reason=reason,
    )


def _owner_media_file(
    artifact: StrmArtifact,
    source: MediaFile | None,
    representative: dict[int, int],
) -> int | None:
    if source is not None:
        return source.id
    if artifact.series_id is not None:
        return representative.get(artifact.series_id)
    return None
