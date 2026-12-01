from __future__ import annotations

from dataclasses import replace

from app.domain.models.strm_artifact import StrmArtifact
from app.domain.services.strm_planner import StrmArtifactSpec
from app.domain.services.strm_reconcile import (
    StrmActualFile,
    plan_changes,
    text_sha256,
)
from app.domain.values.paths import path_key
from app.domain.values.strm import StrmWriteOptions
from tests.unit.test_strm_planner import make_show
from tests.unit.test_task_progress import make_media_file

SOURCE = "/media/tv/Show/01.mkv"
DST = "/mirror/Show/01.strm"


def make_spec(**overrides) -> StrmArtifactSpec:
    values = dict(
        kind="strm",
        dst_path=DST,
        source_path=SOURCE,
        series_id=10,
        media_file_id=1,
        content_text="u\n",
        source_url=None,
    )
    values.update(overrides)
    return StrmArtifactSpec(**values)


def make_artifact(**overrides) -> StrmArtifact:
    values = dict(
        id=5,
        library_id=1,
        endpoint_id=2,
        series_id=10,
        kind="strm",
        source_path=SOURCE,
        dst_path=DST,
        content_sha256=text_sha256("u\n"),
        content_text="u\n",
        source_url=None,
        size_bytes=3,
        mtime_ms=10,
        state="active",
        created_at_ms=1,
        updated_at_ms=1,
    )
    values.update(overrides)
    return StrmArtifact(**values)


def make_media(**overrides):
    media = make_media_file(
        1,
        season=1,
        parent="/media/tv/Show",
        path=SOURCE,
        name="01.mkv",
    )
    return replace(media, **overrides) if overrides else media


def run(
    *,
    expected=(),
    registered=(),
    actual=None,
    media=None,
    series=None,
    eligible=None,
    active=None,
    representative=None,
    options=None,
    force_delete=False,
):
    media = media if media is not None else make_media()
    series = series if series is not None else make_show()
    return plan_changes(
        expected=list(expected),
        registered=list(registered),
        actual=actual or {},
        media_files_by_path={path_key(media.path): media},
        series_by_id={series.id: series},
        eligible_series_ids={series.id} if eligible is None else eligible,
        active_series_ids={series.id} if active is None else active,
        representative_media_file_by_series=(
            {series.id: media.id} if representative is None else representative
        ),
        write_options=options or StrmWriteOptions(),
        force_delete=force_delete,
    )


def test_creates_missing_and_conflicts_on_user_file() -> None:
    changes = run(expected=[make_spec()])
    assert [(change.kind, change.change) for change in changes] == [("strm", "create")]

    changes = run(
        expected=[make_spec()],
        actual={path_key(DST): StrmActualFile(DST, 3, 10)},
    )
    assert changes[0].change == "conflict"
    assert "非本工具" in (changes[0].reason or "")


def test_unchanged_registered_artifact_is_not_changed() -> None:
    changes = run(
        expected=[make_spec()],
        registered=[make_artifact()],
        actual={path_key(DST): StrmActualFile(DST, 3, 10)},
    )
    assert changes == []


def test_url_change_updates_with_previous_content() -> None:
    changes = run(
        expected=[make_spec(content_text="new\n")],
        registered=[make_artifact(content_text="old\n", content_sha256=text_sha256("old\n"))],
        actual={path_key(DST): StrmActualFile(DST, 3, 10)},
    )
    assert len(changes) == 1
    assert changes[0].change == "update"
    assert changes[0].content_text == "new\n"
    assert changes[0].previous_content == "old\n"
    assert changes[0].previous_sha256 == text_sha256("old\n")


def test_external_drift_conflicts() -> None:
    changes = run(
        expected=[make_spec(content_text="new\n")],
        registered=[make_artifact()],
        actual={path_key(DST): StrmActualFile(DST, 999, 10)},
    )
    assert changes[0].change == "conflict"
    assert "外部修改" in (changes[0].reason or "")


def test_missing_source_deletes_registered_artifact() -> None:
    media = make_media(index_state="missing")
    changes = run(
        registered=[make_artifact()],
        media=media,
        actual={path_key(DST): StrmActualFile(DST, 3, 10)},
    )
    assert len(changes) == 1
    assert changes[0].change == "delete"
    assert changes[0].content_text == "u\n"


def test_unmatched_source_keeps_registered_artifact() -> None:
    media = make_media()
    series = make_show(match_state="unmatched")
    changes = run(
        registered=[make_artifact()],
        media=media,
        series=series,
        eligible=set(),
        active={series.id},
    )
    assert changes == []


def test_disabled_nfo_switch_deletes_registered_nfo() -> None:
    changes = run(
        registered=[
            make_artifact(
                kind="episode_nfo",
                dst_path="/mirror/Show/01.nfo",
                content_text="<episodedetails/>",
                content_sha256=text_sha256("<episodedetails/>"),
            )
        ],
        options=StrmWriteOptions(nfo=False),
    )
    assert len(changes) == 1
    assert changes[0].change == "delete"


def test_series_level_artifact_is_kept_while_series_is_active_but_unmatched() -> None:
    media = make_media()
    series = make_show(match_state="unmatched")
    changes = run(
        registered=[
            make_artifact(
                kind="poster",
                source_path=None,
                dst_path="/mirror/Show/poster.jpg",
                content_text=None,
                content_sha256=None,
                source_url="https://img/p.jpg",
            )
        ],
        media=media,
        series=series,
        eligible=set(),
        active={series.id},
    )
    assert changes == []


def test_missing_registered_file_is_recreated() -> None:
    changes = run(expected=[make_spec()], registered=[make_artifact()])
    assert len(changes) == 1
    assert changes[0].change == "create"


def test_scoped_plan_keeps_out_of_scope_series_artifacts() -> None:
    changes = plan_changes(
        expected=[],
        registered=[make_artifact(series_id=20)],
        actual={},
        media_files_by_path={},
        series_by_id={20: make_show(id=20)},
        eligible_series_ids=set(),
        active_series_ids=set(),
        representative_media_file_by_series={20: 1},
        write_options=StrmWriteOptions(),
        force_delete=False,
        scoped_series_ids={10},
    )

    assert changes == []


def test_delete_preview_marks_drifted_registered_file_as_conflict() -> None:
    changes = run(
        registered=[make_artifact()],
        actual={path_key(DST): StrmActualFile(DST, 999, 10)},
    )

    assert len(changes) == 1
    assert changes[0].change == "conflict"
    assert "外部修改" in (changes[0].reason or "")


def test_force_delete_deletes_all_active_artifacts() -> None:
    changes = run(
        registered=[make_artifact()],
        actual={path_key(DST): StrmActualFile(DST, 3, 10)},
        force_delete=True,
    )
    assert len(changes) == 1
    assert changes[0].change == "delete"
