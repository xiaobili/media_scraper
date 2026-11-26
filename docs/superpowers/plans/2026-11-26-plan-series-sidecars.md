# 剧集级产物计划级分组 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `tvshow.nfo`、`poster.jpg`、`fanart.jpg`、`seasonNN-poster.jpg` 在执行计划中按目标路径只出现一次、只下载/写入一次，并作为计划级分组展示。

**Architecture:** 新增 `plan_series_sidecars` 表保存剧集级产物（每个目标一行、逐文件状态）；计划条目只保留单集级产物（分集 NFO 与缩略图）。执行时按剧集分组，条目全部尝试完后统一写该剧产物；写操作仍记在代表条目上，撤销复用现有回放。

**Tech Stack:** Python 3.14 + FastAPI + SQLAlchemy 2（同步）+ SQLite STRICT + Alembic；Vue 3 + TypeScript + zod + vue-i18n + Vitest。

**Spec:** `docs/adr/0009-plan-level-series-sidecars.md`（术语见 `GLOSSARY.md` 的「剧集级产物」「单集级产物」）

## Global Constraints

- 后端验证命令：`cd backend && uv run pytest`；`uv run ruff check .`；`uv run mypy app`。
- 前端验证命令：`cd frontend && pnpm test`；`pnpm typecheck`；`pnpm lint`。
- 所有 SQLite 表必须是 `STRICT`；迁移是原生 SQL，禁止 ORM 建表。
- 时间戳一律 UTC 毫秒（INTEGER）；路径一律绝对 POSIX 风格，以 `/` 开头。
- 用户可见文案只能来自 `frontend/src/i18n/zh-CN.json`，不得硬编码在组件里。
- `plan_series_sidecars` 的唯一键是 `(plan_id, dst_path)`；同一计划同一目标路径只允许一行。
- 剧集级产物写失败不得改变任何计划条目的状态；计划整体记 `partial`，可通过「重试失败条目」恢复。
- 目标文件已存在时记 `skipped`，不得下载图片，不得覆盖（FR-W07；计划级覆盖开关不在本计划范围）。

## Review Focus

1. 同一剧集多集：`tvshow.nfo` / `poster.jpg` / `fanart.jpg` / `seasonNN-poster.jpg` 各只出现一行、执行时各只请求一次。
2. 目标已存在（上次刮削留下）：状态为 `skipped`，图片下载函数一次都不应被调用。
3. 某部剧的条目全部失败或跳过：剧集级产物仍按分组尝试；产物失败只让计划变 `partial`，条目状态不变。
4. 多季：`season01-poster.jpg` 与 `season02-poster.jpg` 是两份，不能被错误合并；`tvshow.nfo` 仍只一份。
5. 撤销：剧集级产物的上传操作记在该剧第一条计划条目上，撤销能删除本工具新建的文件且不误删用户既有文件。

---

### Task 1: 数据库表与回填迁移

**Files:**
- Modify: `backend/app/adapters/db/schema.sql`（在 `plan_items` 索引之后新增表与索引）
- Create: `backend/migrations/versions/0003_plan_series_sidecars.py`
- Modify: `backend/tests/integration/test_migrations.py`

**Interfaces:**
- Produces: 表 `plan_series_sidecars(id, plan_id, series_id, series_title, folder_path, kind, dst_path, url, season, status, error_message, created_at_ms, updated_at_ms)`；`kind ∈ {series_nfo, poster, fanart, season_poster}`；`status ∈ {pending, succeeded, skipped, failed}`；`UNIQUE(plan_id, dst_path)`。
- Produces: Alembic revision `0003_plan_series_sidecars`，`down_revision = "0002_task_logs"`。
- Produces: 回填规则——旧 `plan_items.sidecar_json` 中的 `series_nfo` 与 `images` 里 `kind ∈ {poster, fanart, season_poster}` 的条目，按 `(plan_id, dst)` 去重后写入新表；旧 JSON 不修改。

- [ ] **Step 1: 更新迁移测试的期望计数并新增回填测试（RED）**

在 `backend/tests/integration/test_migrations.py` 中把两处计数改成新值：

```python
assert len(baseline) == 42  # 17 tables + 24 indexes + 1 view
assert table_count == 18  # 17 application tables + alembic_version
```

新增回填测试与种子函数（追加到文件末尾）：

```python
def seed_legacy_plan(database: Path) -> None:
    connection = sqlite3.connect(database)
    try:
        connection.executescript(
            """
            INSERT INTO source_endpoints
                (id, name, type, base_path, capabilities_json, writable,
                 created_at_ms, updated_at_ms)
            VALUES (1, 'local', 'local', '/media', '{}', 1, 1, 1);
            INSERT INTO libraries
                (id, name, endpoint_id, root_path, root_path_key, media_type,
                 created_at_ms, updated_at_ms)
            VALUES (1, 'TV', 1, '/media/tv', '/media/tv', 'tv', 1, 1);
            INSERT INTO series
                (id, library_id, folder_path, folder_path_key, parsed_title,
                 parsed_title_key, media_type, title, created_at_ms, updated_at_ms)
            VALUES (1, 1, '/media/tv/Show', '/media/tv/show', 'Show', 'show',
                    'tv', 'Show', 1, 1);
            INSERT INTO media_files
                (id, library_id, endpoint_id, series_id, path, path_key, parent_path,
                 name, ext, size_bytes, mtime_ms, parse_state, created_at_ms, updated_at_ms)
            VALUES (1, 1, 1, 1, '/media/tv/Show/Show.S01E01.mkv',
                    '/media/tv/show/show.s01e01.mkv', '/media/tv/Show',
                    'Show.S01E01.mkv', '.mkv', 1, 1, 'parsed', 1, 1);
            INSERT INTO plans
                (id, library_id, mode, status, summary_json, created_at_ms, updated_at_ms)
            VALUES (1, 1, 'archive', 'completed', '{}', 10, 10);
            INSERT INTO plan_items
                (id, plan_id, media_file_id, action, src_path, dst_path, sidecar_json,
                 status, created_at_ms, updated_at_ms)
            VALUES (1, 1, 1, 'archive', '/media/tv/Show/Show.S01E01.mkv',
                    '/media/tv/Show/Season 01/Show - S01E01.mkv',
                    '{"series_nfo":{"dst":"/media/tv/Show/tvshow.nfo"},"images":[{"kind":"poster","url":"https://img/p.jpg","dst":"/media/tv/Show/poster.jpg"}]}',
                    'succeeded', 10, 10);
            INSERT INTO operations
                (plan_id, plan_item_id, endpoint_id, seq, op_type, dst_path,
                 created_object, status, created_at_ms)
            VALUES (1, 1, 1, 1, 'upload', '/media/tv/Show/tvshow.nfo', 1, 'succeeded', 11);
            """
        )
        connection.commit()
    finally:
        connection.close()


def test_0003_backfills_series_sidecars_from_item_json(tmp_path: Path) -> None:
    database = tmp_path / "migrated.db"
    config = alembic_config(database)
    command.upgrade(config, "0002_task_logs")
    seed_legacy_plan(database)
    command.upgrade(config, "head")

    connection = sqlite3.connect(database)
    try:
        rows = connection.execute(
            "SELECT kind, dst_path, url, season, status FROM plan_series_sidecars "
            "WHERE plan_id = 1 ORDER BY kind"
        ).fetchall()
    finally:
        connection.close()

    assert rows == [
        ("poster", "/media/tv/Show/poster.jpg", "https://img/p.jpg", None, "skipped"),
        ("series_nfo", "/media/tv/Show/tvshow.nfo", None, None, "succeeded"),
    ]
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && uv run pytest tests/integration/test_migrations.py -v`
Expected: FAIL —— `test_migration_chain_matches_schema_sql` 计数不符；`test_0003_backfills...` 报 `no such table: plan_series_sidecars`。

- [ ] **Step 3: 在 `schema.sql` 增加表与索引**

在 `plan_items` 的两个索引之后追加：

```sql
CREATE TABLE plan_series_sidecars (
    id             INTEGER PRIMARY KEY,
    plan_id        INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    series_id      INTEGER NOT NULL REFERENCES series(id) ON DELETE RESTRICT,
    series_title   TEXT    NOT NULL,
    folder_path    TEXT    NOT NULL,
    kind           TEXT    NOT NULL CHECK (kind IN ('series_nfo', 'poster', 'fanart', 'season_poster')),
    dst_path       TEXT    NOT NULL,
    url            TEXT,
    season         INTEGER CHECK (season IS NULL OR season >= 0),
    status         TEXT    NOT NULL DEFAULT 'pending'
                           CHECK (status IN ('pending', 'succeeded', 'skipped', 'failed')),
    error_message  TEXT,
    created_at_ms  INTEGER NOT NULL,
    updated_at_ms  INTEGER NOT NULL,
    UNIQUE (plan_id, dst_path)
) STRICT;

CREATE INDEX idx_plan_series_sidecars_plan ON plan_series_sidecars(plan_id, id);
```

- [ ] **Step 4: 创建迁移 `0003_plan_series_sidecars.py`**

文件头与结构：

```python
from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

from alembic import op

revision = "0003_plan_series_sidecars"
down_revision = "0002_task_logs"
branch_labels = None
depends_on = None

_SEASON_RE = re.compile(r"season(\d+)-poster\.jpg$", re.IGNORECASE)
_EXECUTED_PLAN_STATUSES = {"completed", "partial", "undone", "partially_undone"}
_SERIES_IMAGE_KINDS = {"poster", "fanart", "season_poster"}

# 把 Step 3 写入 schema.sql 的那两条语句原样复制进来：
#   CREATE TABLE plan_series_sidecars (...) STRICT;
#   CREATE INDEX idx_plan_series_sidecars_plan ON plan_series_sidecars(plan_id, id);
_DDL = """\
"""


def upgrade() -> None:
    for statement in _DDL.split(";"):
        statement = statement.strip()
        if statement:
            op.get_bind().exec_driver_sql(statement)
    _backfill(op.get_bind())


def downgrade() -> None:
    op.get_bind().exec_driver_sql("DROP INDEX IF EXISTS idx_plan_series_sidecars_plan")
    op.get_bind().exec_driver_sql("DROP TABLE IF EXISTS plan_series_sidecars")


def _backfill(connection) -> None:
    rows = connection.exec_driver_sql(
        "SELECT pi.plan_id, pi.sidecar_json, mf.series_id, "
        "COALESCE(s.title, s.parsed_title) AS series_title, "
        "p.status AS plan_status, p.created_at_ms "
        "FROM plan_items pi "
        "JOIN media_files mf ON mf.id = pi.media_file_id "
        "JOIN series s ON s.id = mf.series_id "
        "JOIN plans p ON p.id = pi.plan_id "
        "ORDER BY pi.plan_id, pi.id"
    ).mappings().all()
    seen: set[tuple[int, str]] = set()
    for row in rows:
        try:
            sidecars = json.loads(row["sidecar_json"] or "{}")
        except ValueError:
            continue
        if not isinstance(sidecars, dict):
            continue
        for kind, dst, url, season in _legacy_series_files(sidecars):
            key = (int(row["plan_id"]), dst)
            if key in seen:
                continue
            seen.add(key)
            status = _backfill_status(connection, int(row["plan_id"]), dst, str(row["plan_status"]))
            connection.exec_driver_sql(
                "INSERT INTO plan_series_sidecars "
                "(plan_id, series_id, series_title, folder_path, kind, dst_path, url, season, "
                "status, error_message, created_at_ms, updated_at_ms) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)",
                (
                    int(row["plan_id"]),
                    int(row["series_id"]),
                    str(row["series_title"]),
                    str(PurePosixPath(dst).parent),
                    kind,
                    dst,
                    url,
                    season,
                    status,
                    int(row["created_at_ms"]),
                    int(row["created_at_ms"]),
                ),
            )


def _legacy_series_files(
    sidecars: dict[str, object],
) -> list[tuple[str, str, str | None, int | None]]:
    files: list[tuple[str, str, str | None, int | None]] = []
    series_nfo = sidecars.get("series_nfo")
    if isinstance(series_nfo, dict) and isinstance(series_nfo.get("dst"), str):
        files.append(("series_nfo", series_nfo["dst"], None, None))
    images = sidecars.get("images")
    if isinstance(images, list):
        for image in images:
            if not isinstance(image, dict):
                continue
            kind = image.get("kind")
            dst = image.get("dst")
            url = image.get("url")
            if kind not in _SERIES_IMAGE_KINDS or not isinstance(dst, str):
                continue
            if not isinstance(url, str):
                continue
            match = _SEASON_RE.search(dst)
            season = int(match.group(1)) if kind == "season_poster" and match else None
            files.append((kind, dst, url, season))
    return files


def _backfill_status(connection, plan_id: int, dst: str, plan_status: str) -> str:
    succeeded = connection.exec_driver_sql(
        "SELECT 1 FROM operations WHERE plan_id = ? AND dst_path = ? "
        "AND op_type = 'upload' AND status = 'succeeded' LIMIT 1",
        (plan_id, dst),
    ).first()
    if succeeded is not None:
        return "succeeded"
    if plan_status in _EXECUTED_PLAN_STATUSES:
        return "skipped"
    return "pending"
```

- [ ] **Step 5: 运行迁移测试确认通过**

Run: `cd backend && uv run pytest tests/integration/test_migrations.py -v`
Expected: PASS（4 个测试）。

- [ ] **Step 6: 运行全量后端测试**

Run: `cd backend && uv run pytest`
Expected: PASS。

- [ ] **Step 7: 提交**

```bash
git add backend/app/adapters/db/schema.sql backend/migrations/versions/0003_plan_series_sidecars.py backend/tests/integration/test_migrations.py
git commit -m "feat(backend): add plan series sidecar table and backfill"
```

---

### Task 2: 领域模型、计划生成与 API（expand：先并存，不改执行行为）

**Files:**
- Modify: `backend/app/domain/models/plan.py`
- Modify: `backend/app/domain/services/plan_builder.py`
- Modify: `backend/app/application/plan_service.py`
- Modify: `backend/app/adapters/db/repositories/plans.py`
- Modify: `backend/app/api/schemas/enums.py`
- Modify: `backend/app/api/schemas/plans.py`
- Create: `backend/tests/unit/test_plan_builder.py`
- Modify: `backend/tests/api/test_plans.py`（只新增断言，不删除旧断言；旧行为本任务仍保留）

**Interfaces:**
- Produces: `NewSeriesSidecar(series_id: int, series_title: str, folder_path: str, kind: str, dst: str, url: str | None = None, season: int | None = None)`。
- Produces: `SeriesSidecar`（含 `id, plan_id, series_id, series_title, folder_path, kind, dst, url, season, status, error_message, created_at_ms, updated_at_ms`）。
- Produces: `Plan.series_sidecars: tuple[SeriesSidecar, ...] = ()`。
- Produces: `PlanBuildResult(items: list[NewPlanItem], series_sidecars: list[NewSeriesSidecar])` 与 `build_plan(library, mode, entries) -> PlanBuildResult`。
- Produces: `PlanRepository.create(..., series_sidecars: Sequence[NewSeriesSidecar] = ())`、`PlanRepository.update_series_sidecar_status(sidecar_id: int, status: str, error_message: str | None, now_ms: int) -> None`。
- Produces: `PlanOut.series_sidecars: list[PlanSeriesSidecarOut]`；`PlanSeriesSidecarKind = Literal["series_nfo", "poster", "fanart", "season_poster"]`；`PlanSeriesSidecarStatus = Literal["pending", "succeeded", "skipped", "failed"]`。
- 本任务**不改变**现有行为：`NewPlanItem.sidecars` 仍保留 `series_nfo` 与系列图片，执行层仍按条目写入；Task 3 再切换。

- [ ] **Step 1: 写计划生成的失败测试**

Create `backend/tests/unit/test_plan_builder.py`:

```python
from __future__ import annotations

from dataclasses import replace

from app.domain.models.library import Library
from app.domain.models.media_file import MediaFile
from app.domain.models.series import Series
from app.domain.services.plan_builder import PlanEntry, build_plan
from app.domain.values.media_type import MediaType


def make_library(root: str = "/media/tv") -> Library:
    return Library(
        id=1,
        name="TV",
        endpoint_id=1,
        root_path=root,
        media_type=MediaType.TV,
        default_provider="tmdb",
        provider_fallback=[],
        language="zh-CN",
        exclusions={},
        templates={},
        scan_schedule=None,
        auto_execute=False,
        writable=True,
        last_scan_at_ms=None,
        created_at_ms=1,
        updated_at_ms=1,
    )


def make_series(folder_path: str = "/media/tv/Show") -> Series:
    return Series(
        id=7,
        library_id=1,
        folder_path=folder_path,
        parsed_title="Show",
        parsed_year=2008,
        media_type=MediaType.TV,
        provider="tmdb",
        provider_subject_id="1396",
        match_state="matched",
        confidence=0.95,
        title="Show",
        original_title="Show",
        overview=None,
        premiered_date="2008-01-20",
        status="Ended",
        rating=9.0,
        votes=10,
        genres=[],
        studios=[],
        actors=[],
        external_ids={},
        poster_url="https://img/poster.jpg",
        fanart_url="https://img/fanart.jpg",
        total_seasons=1,
        total_episodes=2,
        last_scraped_at_ms=1,
        created_at_ms=1,
        updated_at_ms=1,
    )


def make_media_file(episode: int, season: int = 1, parent: str = "/media/tv/Show/Season 01") -> MediaFile:
    return MediaFile(
        id=episode,
        library_id=1,
        endpoint_id=1,
        series_id=7,
        path=f"{parent}/Show.S01E{episode:02d}.mkv",
        parent_path=parent,
        name=f"Show.S01E{episode:02d}.mkv",
        ext=".mkv",
        size_bytes=1,
        mtime_ms=1,
        season_number=season,
        episode_start=episode,
        episode_end=episode,
        episode_title_hint=None,
        quality=None,
        source_tag=None,
        video_codec=None,
        audio_codec=None,
        release_group=None,
        subtitle_language=None,
        version=None,
        parse_state="parsed",
        parse_confidence=1.0,
        index_state="active",
        last_scan_task_id=None,
        created_at_ms=1,
        updated_at_ms=1,
    )


def test_archive_dedupes_series_sidecars_across_episodes() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1),
            episode_title="Pilot",
            episode_still_url="https://img/still1.jpg",
            season_poster_url="https://img/season1.jpg",
        ),
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(2),
            episode_title="Episode 2",
            episode_still_url="https://img/still2.jpg",
            season_poster_url="https://img/season1.jpg",
        ),
    ]

    result = build_plan(make_library(), "archive", entries)

    assert [(sidecar.kind, sidecar.dst) for sidecar in result.series_sidecars] == [
        ("series_nfo", "/media/tv/Show (2008)/tvshow.nfo"),
        ("poster", "/media/tv/Show (2008)/poster.jpg"),
        ("fanart", "/media/tv/Show (2008)/fanart.jpg"),
        ("season_poster", "/media/tv/Show (2008)/season01-poster.jpg"),
    ]
    assert result.series_sidecars[3].season == 1


def test_rename_uses_series_folder_path_for_series_sidecars() -> None:
    media = replace(make_media_file(1, parent="/media/tv/Show/Season 01"))
    result = build_plan(
        make_library(),
        "rename_in_place",
        [PlanEntry(series=make_series("/media/tv/Show"), media_file=media)],
    )

    assert result.items[0].dst_path == "/media/tv/Show/Season 01/Show - S01E01.mkv"
    assert [sidecar.dst for sidecar in result.series_sidecars] == [
        "/media/tv/Show/tvshow.nfo",
        "/media/tv/Show/poster.jpg",
        "/media/tv/Show/fanart.jpg",
    ]


def test_season_posters_are_deduped_per_season() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1, season=1),
            season_poster_url="https://img/season1.jpg",
        ),
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1, season=2, parent="/media/tv/Show/Season 02"),
            season_poster_url="https://img/season2.jpg",
        ),
    ]

    result = build_plan(make_library(), "rename_in_place", entries)

    season_posters = [
        sidecar for sidecar in result.series_sidecars if sidecar.kind == "season_poster"
    ]
    assert [(sidecar.dst, sidecar.season) for sidecar in season_posters] == [
        ("/media/tv/Show/season01-poster.jpg", 1),
        ("/media/tv/Show/season02-poster.jpg", 2),
    ]
```

Run: `cd backend && uv run pytest tests/unit/test_plan_builder.py -v`
Expected: FAIL —— `build_plan` 不存在。

- [ ] **Step 2: 扩展领域模型**

`backend/app/domain/models/plan.py` 增加：

```python
@dataclass(frozen=True, slots=True)
class NewSeriesSidecar:
    series_id: int
    series_title: str
    folder_path: str
    kind: str
    dst: str
    url: str | None = None
    season: int | None = None


@dataclass(frozen=True, slots=True)
class SeriesSidecar:
    id: int
    plan_id: int
    series_id: int
    series_title: str
    folder_path: str
    kind: str
    dst: str
    url: str | None
    season: int | None
    status: str
    error_message: str | None
    created_at_ms: int
    updated_at_ms: int
```

`Plan` 末尾追加：

```python
    series_sidecars: tuple[SeriesSidecar, ...] = ()
```

- [ ] **Step 3: 让 `build_plan` 产出计划级产物（暂不删除条目上的系列产物）**

在 `plan_builder.py` 中新增 `PlanBuildResult` 与 `build_plan`，把现有 `build_plan_items` 主体迁入并改名（同步更新 `plan_service.py` 的唯一调用点；没有测试直接引用旧函数）。新增去重逻辑：

```python
@dataclass(frozen=True, slots=True)
class PlanBuildResult:
    items: list[NewPlanItem]
    series_sidecars: list[NewSeriesSidecar]


def build_plan(library: Library, mode: str, entries: list[PlanEntry]) -> PlanBuildResult:
    items: list[NewPlanItem] = []
    series_files: dict[str, NewSeriesSidecar] = {}

    def add_series_file(
        entry: PlanEntry, folder: PurePosixPath, kind: str, name: str,
        *, url: str | None = None, season: int | None = None,
    ) -> None:
        dst = str(folder / name)
        if dst in series_files:
            return
        series_files[dst] = NewSeriesSidecar(
            series_id=entry.series.id,
            series_title=entry.series.title or entry.series.parsed_title,
            folder_path=str(folder),
            kind=kind,
            dst=dst,
            url=url,
            season=season,
        )

    for entry in entries:
        ... 现有 item 构造逻辑不变 ...
        if series_has_series_dir:
            add_series_file(entry, series_folder, "series_nfo", "tvshow.nfo")
            if series.poster_url:
                add_series_file(entry, series_folder, "poster", "poster.jpg", url=series.poster_url)
            if series.fanart_url:
                add_series_file(entry, series_folder, "fanart", "fanart.jpg", url=series.fanart_url)
        if series_has_series_dir and entry.season_poster_url:
            add_series_file(
                entry, series_folder, "season_poster",
                f"season{season:02d}-poster.jpg",
                url=entry.season_poster_url, season=season,
            )
        items.append(...)

    return PlanBuildResult(items=items, series_sidecars=list(series_files.values()))
```

注意：本步骤保留条目上的 `series_nfo` 与系列图片，确保执行行为不变。

- [ ] **Step 4: 运行计划生成测试确认通过**

Run: `cd backend && uv run pytest tests/unit/test_plan_builder.py -v`
Expected: PASS。

- [ ] **Step 5: 持久化与 API 暴露**

`plan_service.py` 改为 `result = build_plan(...)`，`items=result.items, series_sidecars=result.series_sidecars`。

`repositories/plans.py`：
- `create` 签名增加关键字参数 `series_sidecars: Sequence[NewSeriesSidecar] = ()`，在插入 items 后逐行插入新表。
- `get` 同时查询 `plan_series_sidecars WHERE plan_id = ? ORDER BY id`。
- `_to_plan(row, items, series_sidecars=())`；`list_by_library` / `list_page` 传空元组。
- 新增 `update_series_sidecar_status(...)`。
- 新增 `_to_series_sidecar(row)`。

`api/schemas/enums.py` 增加：

```python
PlanSeriesSidecarKind = Literal["series_nfo", "poster", "fanart", "season_poster"]
PlanSeriesSidecarStatus = Literal["pending", "succeeded", "skipped", "failed"]
```

`api/schemas/plans.py` 增加 `PlanSeriesSidecarOut` 并在 `PlanOut` 增加 `series_sidecars: list[PlanSeriesSidecarOut]`：

```python
class PlanSeriesSidecarOut(BaseModel):
    id: int
    series_id: int
    series_title: str
    folder_path: str
    kind: PlanSeriesSidecarKind
    dst: str
    url: str | None
    season: int | None
    status: PlanSeriesSidecarStatus
    error_message: str | None
```

- [ ] **Step 6: 增加 API 断言（不删除旧断言）**

在 `backend/tests/api/test_plans.py::test_archive_plan_execute_and_undo` 中，在现有 item 断言之后追加：

```python
    series_sidecars = plan["series_sidecars"]
    assert [(sidecar["kind"], sidecar["dst"]) for sidecar in series_sidecars] == [
        ("series_nfo", str(media_root / "tv/Show (2008)/tvshow.nfo")),
    ]
    assert series_sidecars[0]["status"] == "pending"
    assert series_sidecars[0]["series_title"] == "Show"
```

（当前 Fake provider 没有海报/背景图，因此只有 `series_nfo`。）

Run: `cd backend && uv run pytest tests/api/test_plans.py -v`
Expected: PASS。

- [ ] **Step 7: 全量后端测试与静态检查**

Run: `cd backend && uv run pytest && uv run ruff check . && uv run mypy app`
Expected: 全部 PASS。

- [ ] **Step 8: 提交**

```bash
git add backend/app/domain/models/plan.py backend/app/domain/services/plan_builder.py backend/app/application/plan_service.py backend/app/adapters/db/repositories/plans.py backend/app/api/schemas/enums.py backend/app/api/schemas/plans.py backend/tests/unit/test_plan_builder.py backend/tests/api/test_plans.py
git commit -m "feat(backend): expose plan-level series sidecars"
```

---

### Task 3: 执行、失败隔离、重试与撤销（contract：条目只留单集级产物）

**Files:**
- Modify: `backend/app/domain/services/plan_builder.py`
- Modify: `backend/app/adapters/db/repositories/plans.py`
- Modify: `backend/app/application/execute_service.py`
- Modify: `backend/tests/api/test_plans.py`
- Create: `backend/tests/api/test_plan_series_sidecars.py`

**Interfaces:**
- Consumes: Task 1 的表、Task 2 的 `SeriesSidecar` / `Plan.series_sidecars` / `update_series_sidecar_status`。
- Produces: `ExecuteService` 的剧集分组执行；`_write_sidecars` 只写 `episode_nfo` 与 `kind == "thumb"` 的图片。
- Produces: `_upload_image(...) -> str` 返回 `"succeeded" | "skipped" | "failed"`；`_execute_series_sidecar(...) -> tuple[str, str | None]`。
- Produces: 计划最终状态——任一剧集级产物 `failed` 时，即使所有条目成功也记 `partial`；`only_failed=True` 重试 `status ∈ {failed, pending}` 的剧集级产物。

- [ ] **Step 1: 写执行行为测试（RED）**

Create `backend/tests/api/test_plan_series_sidecars.py`（基于 `test_plan_gaps.setup_two_file_library` 的流程，但 provider 带图片并完成刮削）：

```python
from __future__ import annotations

import os
import tempfile
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from app.domain.values.metadata import EpisodeMetadata, SeasonMetadata
from app.errors import StorageError
from tests.api.test_plan_gaps import setup_two_file_library
from tests.api.test_plans import PlanFakeProvider
from tests.conftest import wait_for_task


class ArtworkProvider(PlanFakeProvider):
    def get_series(self, subject_id: str, language: str):
        base = super().get_series(subject_id, language)
        return replace(
            base,
            poster_url="https://img/poster.jpg",
            fanart_url="https://img/fanart.jpg",
            seasons=(
                SeasonMetadata(
                    season_number=1,
                    poster_url="https://img/season1.jpg",
                    episodes=(
                        EpisodeMetadata(season_number=1, episode_number=1, title="Pilot",
                                        still_url="https://img/still1.jpg"),
                        EpisodeMetadata(season_number=1, episode_number=2, title="Episode 2",
                                        still_url="https://img/still2.jpg"),
                    ),
                ),
            ),
        )


class FakeImageFetcher:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def fetch(self, url: str) -> Path:
        self.calls.append(url)
        handle, name = tempfile.mkstemp(suffix=".img")
        os.close(handle)
        Path(name).write_bytes(b"image")
        return Path(name)


def setup_artwork_library(client: TestClient, media_root: Path) -> tuple[dict, int]:
    library, _series = setup_two_file_library(client, media_root)
    # 覆盖同名 provider；匹配已完成，接着用带图片的 provider 刮削即可。
    client.app.state.provider_registry.register(ArtworkProvider())
    series = client.get(f"/api/v1/libraries/{library['id']}/series").json()["data"]["items"][0]
    scraped = client.post(f"/api/v1/series/{series['id']}/scrape", json={})
    wait_for_task(client, scraped.json()["data"]["id"])
    return library, int(series["id"])


def create_confirmed(client: TestClient, library_id: int) -> dict:
    response = client.post(f"/api/v1/libraries/{library_id}/plans", json={"mode": "archive"})
    task = wait_for_task(client, response.json()["data"]["id"])
    plan_id = task["result"]["plan_id"]
    client.post(f"/api/v1/plans/{plan_id}/confirm")
    return client.get(f"/api/v1/plans/{plan_id}").json()["data"]


def test_series_sidecars_are_listed_once(client: TestClient, media_root: Path) -> None:
    library, _series_id = setup_artwork_library(client, media_root)
    plan = create_confirmed(client, library["id"])

    kinds = [sidecar["kind"] for sidecar in plan["series_sidecars"]]
    assert sorted(kinds) == ["fanart", "poster", "season_poster", "series_nfo"]
    for item in plan["items"]:
        assert "series_nfo" not in item["sidecars"]
        assert item["sidecars"].get("images", []) == []


def test_execute_writes_and_downloads_series_artifacts_once(
    client: TestClient, media_root: Path
) -> None:
    library, _series_id = setup_artwork_library(client, media_root)
    plan = create_confirmed(client, library["id"])
    fetcher = FakeImageFetcher()
    client.app.state.execute_service._image_fetcher = fetcher

    executed = client.post(f"/api/v1/plans/{plan['id']}/execute")
    task = wait_for_task(client, executed.json()["data"]["id"])
    assert task["status"] == "succeeded"

    folder = media_root / "tv/Show (2008)"
    for name in ("tvshow.nfo", "poster.jpg", "fanart.jpg", "season01-poster.jpg"):
        assert (folder / name).exists()
    assert fetcher.calls.count("https://img/poster.jpg") == 1
    assert fetcher.calls.count("https://img/fanart.jpg") == 1
    assert fetcher.calls.count("https://img/season1.jpg") == 1
    assert fetcher.calls.count("https://img/still1.jpg") == 1
    assert fetcher.calls.count("https://img/still2.jpg") == 1
    detail = client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    assert {sidecar["status"] for sidecar in detail["series_sidecars"]} == {"succeeded"}


def test_existing_series_artifact_is_skipped_without_download(
    client: TestClient, media_root: Path
) -> None:
    library, _series_id = setup_artwork_library(client, media_root)
    plan = create_confirmed(client, library["id"])
    folder = media_root / "tv/Show (2008)"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "poster.jpg").write_bytes(b"existing")
    fetcher = FakeImageFetcher()
    client.app.state.execute_service._image_fetcher = fetcher

    executed = client.post(f"/api/v1/plans/{plan['id']}/execute")
    wait_for_task(client, executed.json()["data"]["id"])

    assert "https://img/poster.jpg" not in fetcher.calls
    detail = client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    by_kind = {sidecar["kind"]: sidecar["status"] for sidecar in detail["series_sidecars"]}
    assert by_kind["poster"] == "skipped"
    assert (folder / "poster.jpg").read_bytes() == b"existing"


def test_series_sidecar_failure_makes_plan_partial_then_retry_recovers(
    client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series_id = setup_artwork_library(client, media_root)
    plan = create_confirmed(client, library["id"])
    service = client.app.state.execute_service
    original = service._upload_bytes

    def flaky(plan_obj, item, storage, dst, content):
        if dst.endswith("tvshow.nfo"):
            raise StorageError("boom")
        return original(plan_obj, item, storage, dst, content)

    monkeypatch.setattr(service, "_upload_bytes", flaky)
    executed = client.post(f"/api/v1/plans/{plan['id']}/execute")
    first = wait_for_task(client, executed.json()["data"]["id"])
    assert first["status"] == "partial"
    detail = client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    assert detail["status"] == "partial"
    assert all(item["status"] == "succeeded" for item in detail["items"])

    monkeypatch.setattr(service, "_upload_bytes", original)
    retried = client.post(f"/api/v1/plans/{plan['id']}/retry-failed")
    second = wait_for_task(client, retried.json()["data"]["id"])
    assert second["status"] == "succeeded"
    detail = client.get(f"/api/v1/plans/{plan['id']}").json()["data"]
    assert detail["status"] == "completed"
    assert (media_root / "tv/Show (2008)/tvshow.nfo").exists()
```

Run: `cd backend && uv run pytest tests/api/test_plan_series_sidecars.py -v`
Expected: FAIL —— 条目上仍有 `series_nfo`；执行仍只按条目写。

- [ ] **Step 2: 从计划条目中移除系列级产物**

`plan_builder.py`：
- 删除写入 `sidecars["series_nfo"]` 的代码。
- `images` 只保留 `thumb`；删除 poster / fanart / season_poster 的 item 图片追加。
- 保留 `series_files` 去重逻辑（Task 2 已加）。

`repositories/plans.py` 的 `_to_item` 对 `sidecar_json` 做规范化（兼容旧草稿与历史数据）：

```python
def _normalize_sidecars(raw: dict[str, object]) -> dict[str, object]:
    sidecars: dict[str, object] = {}
    episode_nfo = raw.get("episode_nfo")
    if isinstance(episode_nfo, dict):
        sidecars["episode_nfo"] = episode_nfo
    images = raw.get("images")
    kept = [
        image for image in images
        if isinstance(image, dict) and image.get("kind") == "thumb"
    ] if isinstance(images, list) else []
    if kept:
        sidecars["images"] = kept
    for key, value in raw.items():
        if key not in {"episode_nfo", "series_nfo", "images"}:
            sidecars[key] = value
    return sidecars
```

- [ ] **Step 3: 执行层改为按剧集分组**

修改 `execute_service.py`：

1. `execute` 先把 `plan.items` 按 `item.series_id` 分组（保持首次出现顺序）：
   ```python
   groups: dict[int | None, list[PlanItem]] = {}
   for item in plan.items:
       groups.setdefault(item.series_id, []).append(item)
   sidecar_status = {sidecar.id: sidecar.status for sidecar in plan.series_sidecars}
   ```
2. 外层遍历 `groups.items()`，内层保持现有逐条逻辑（仍然调用 `_execute_item(plan, item, library, storage, series_cache)`，不要改签名，现有测试 monkeypatch 依赖它）。
3. 每组条目处理完后，若 `series_id is not None`，遍历 `plan.series_sidecars` 中 `sidecar.series_id == series_id` 的行：
   - `only_failed` 且 `sidecar_status[sidecar.id] not in {"failed", "pending"}` → 跳过；
   - 否则找到代表条目 `next(item for item in plan.items if item.series_id == sidecar.series_id)`，调用 `_execute_series_sidecar`，把返回状态写回 `sidecar_status` 并调用 `self._plans.update_series_sidecar_status(...)`。
4. 最终状态：
   ```python
   sidecar_failed = sum(1 for status in sidecar_status.values() if status == "failed")
   if failed == 0 and sidecar_failed == 0:
       final = "completed"
   elif succeeded > 0:
       final = "partial"
   else:
       final = "failed"
   ```
5. 取消时保持现有立即返回逻辑（当前组剩余的剧集级产物不写）。

- [ ] **Step 4: 实现剧集级产物写入**

新增方法：

```python
def _execute_series_sidecar(
    self,
    plan: Plan,
    sidecar: SeriesSidecar,
    storage: StorageBackend,
    representative: PlanItem,
    series_cache: dict[int, tuple[Series, list[Season], list[Episode]]],
) -> tuple[str, str | None]:
    if storage.exists(sidecar.dst):
        return "skipped", None
    try:
        if sidecar.kind == "series_nfo":
            series, seasons, episodes = self._load_series(sidecar.series_id, series_cache)
            content = build_tvshow_nfo(series, seasons, episodes).encode("utf-8")
            written = self._upload_bytes(plan, representative, storage, sidecar.dst, content)
            return ("succeeded", None) if written else ("skipped", None)
        if sidecar.kind in {"poster", "fanart", "season_poster"}:
            if sidecar.url is None:
                return "failed", "剧集级图片缺少 URL"
            status = self._upload_image(plan, representative, storage, sidecar.url, sidecar.dst)
            return status, None
        return "failed", f"未知的剧集级产物类型: {sidecar.kind}"
    except Exception as exc:
        self._record(
            plan, representative,
            op_type="upload", src=None, dst=sidecar.dst,
            size=None, mtime=None, created_object=False,
            status="failed", error_message=str(exc),
        )
        return "failed", str(exc)
```

`_upload_image` 改为返回 `str`，并在下载前检查目标存在：

```python
def _upload_image(self, plan, item, storage, url, dst) -> str:
    if self._image_fetcher is None:
        return "skipped"
    if storage.exists(dst):
        return "skipped"
    try:
        temp = self._image_fetcher.fetch(url)
    except Exception as exc:
        self._record(..., status="failed", error_message=str(exc))
        return "failed"
    try:
        try:
            storage.upload(str(temp), dst, overwrite=False)
        except FileExistsError:
            return "skipped"
        entry = storage.stat(dst)
        self._record(...)
        return "succeeded"
    finally:
        temp.unlink(missing_ok=True)
```

`_write_sidecars` 删除 `series_nfo` 分支，更新顶部守卫（只检查 `episode_nfo` 与 `images`），并只处理 `kind == "thumb"` 的图片：

```python
for spec in images:
    if not isinstance(spec, dict) or spec.get("kind") != "thumb":
        continue
    ...
```

- [ ] **Step 5: 更新旧的 API 断言**

`backend/tests/api/test_plans.py::test_archive_plan_execute_and_undo`：
- 删除 `assert item["sidecars"]["series_nfo"]["dst"]...`，改为断言 `plan["series_sidecars"]`（Task 2 已加的断言保留）。
- 增加 `assert item["sidecars"].get("images", []) == []`。
- `test_in_place_rename_and_undo` 增加剧集级产物断言：
  ```python
  assert [sidecar["kind"] for sidecar in plan["series_sidecars"]] == ["series_nfo"]
  ```

Run: `cd backend && uv run pytest tests/api/test_plans.py tests/api/test_plan_series_sidecars.py -v`
Expected: PASS。

- [ ] **Step 6: 验证撤销仍然删除剧集级产物**

`test_archive_plan_execute_and_undo` 已覆盖（执行后 `tvshow.nfo` 存在，撤销后不存在）。确认通过即可；若失败，检查 `_record` 是否使用代表条目 id。

- [ ] **Step 7: 全量后端测试与静态检查**

Run: `cd backend && uv run pytest && uv run ruff check . && uv run mypy app`
Expected: 全部 PASS。

- [ ] **Step 8: 提交**

```bash
git add backend/app/domain/services/plan_builder.py backend/app/adapters/db/repositories/plans.py backend/app/application/execute_service.py backend/tests/api/test_plans.py backend/tests/api/test_plan_series_sidecars.py
git commit -m "fix(backend): write series artifacts once per plan"
```

---

### Task 4: 前端类型、计数与剧集级产物区块

**Files:**
- Modify: `frontend/src/domain/plan.ts`
- Modify: `frontend/src/lib/plan.ts`
- Modify: `frontend/src/components/plans/SidecarChips.vue`
- Modify: `frontend/src/components/plans/PlanSummaryBar.vue`
- Create: `frontend/src/components/plans/SeriesSidecars.vue`
- Modify: `frontend/src/pages/PlanDetailPage.vue`
- Modify: `frontend/src/i18n/zh-CN.json`
- Modify: `frontend/tests/component/sidecar-chips.spec.ts`
- Modify: `frontend/tests/component/plan-summary-bar.spec.ts`
- Modify: `frontend/tests/component/plan-detail-page.spec.ts`
- Create: `frontend/tests/component/series-sidecars.spec.ts`

**Interfaces:**
- Consumes: Task 2/3 的 API `series_sidecars`。
- Produces: `planSeriesSidecarSchema` / `PlanSeriesSidecar`；`planDetailSchema.series_sidecars` 默认 `[]`。
- Produces: `planSidecarCounts(plan: Pick<PlanDetail, "items" | "series_sidecars">)` 按唯一 `dst` 计数。
- Produces: `groupSeriesSidecars(sidecars)` 返回按 `series_id` 分组的视图模型。
- Produces: `<SeriesSidecars :sidecars="plan.series_sidecars" />`，`data-testid="plan-series-sidecars"`。

- [ ] **Step 1: 更新类型与计数测试（RED）**

`frontend/src/domain/plan.ts`：
- 删除 `planSidecarsSchema` 的 `series_nfo` 字段。
- 新增：

```ts
export const planSeriesSidecarKindSchema = z.enum([
  "series_nfo",
  "poster",
  "fanart",
  "season_poster",
]);

export const planSeriesSidecarStatusSchema = z.enum([
  "pending",
  "succeeded",
  "skipped",
  "failed",
]);

export const planSeriesSidecarSchema = z.looseObject({
  id: z.number().int(),
  series_id: z.number().int(),
  series_title: z.string(),
  folder_path: z.string(),
  kind: planSeriesSidecarKindSchema,
  dst: z.string(),
  url: z.string().nullable().default(null),
  season: z.number().int().nullable().default(null),
  status: planSeriesSidecarStatusSchema,
  error_message: z.string().nullable().default(null),
});

export type PlanSeriesSidecar = z.infer<typeof planSeriesSidecarSchema>;

export const planDetailSchema = planSummarySchema.extend({
  items: z.array(planItemSchema).default([]),
  series_sidecars: z.array(planSeriesSidecarSchema).default([]),
});
```

`frontend/src/lib/plan.ts` 替换 `planSidecarCounts`：

```ts
export function planSidecarCounts(
  plan: Pick<PlanDetail, "items" | "series_sidecars">,
): { nfo: number; images: number } {
  const nfo = new Set<string>();
  const images = new Set<string>();
  for (const item of plan.items) {
    if (item.sidecars.episode_nfo !== null) nfo.add(item.sidecars.episode_nfo.dst);
    for (const image of item.sidecars.images) images.add(image.dst);
  }
  for (const sidecar of plan.series_sidecars) {
    if (sidecar.kind === "series_nfo") nfo.add(sidecar.dst);
    else images.add(sidecar.dst);
  }
  return { nfo: nfo.size, images: images.size };
}
```

更新 `frontend/tests/component/sidecar-chips.spec.ts`：fixture 删除 `series_nfo`，期望 chip 数从 3 改为 2。

更新 `frontend/tests/component/plan-summary-bar.spec.ts`：条目 fixture 删除 `series_nfo` 与非 `thumb` 图片；在 plan 上增加：

```ts
  series_sidecars: [
    {
      id: 1,
      series_id: 7,
      series_title: "Show",
      folder_path: "/tv/Show",
      kind: "series_nfo",
      dst: "/tv/Show/tvshow.nfo",
      status: "pending",
    },
    {
      id: 2,
      series_id: 7,
      series_title: "Show",
      folder_path: "/tv/Show",
      kind: "poster",
      dst: "/tv/Show/poster.jpg",
      url: "u",
      status: "pending",
    },
  ],
```

期望改为 `NFO 2`、`图片 1`（分集 NFO 1 + 剧集 NFO 1；剧集海报 1）。

Run: `cd frontend && pnpm test tests/component/sidecar-chips.spec.ts tests/component/plan-summary-bar.spec.ts`
Expected: FAIL —— 类型/计数尚未实现。

- [ ] **Step 2: 新增剧集级产物组件测试（RED）**

Create `frontend/tests/component/series-sidecars.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SeriesSidecars from "@/components/plans/SeriesSidecars.vue";
import { planSeriesSidecarSchema } from "@/domain/plan";
import { i18n } from "@/i18n";

const sidecars = [
  planSeriesSidecarSchema.parse({
    id: 1,
    series_id: 7,
    series_title: "Show",
    folder_path: "/tv/Show",
    kind: "series_nfo",
    dst: "/tv/Show/tvshow.nfo",
    status: "succeeded",
  }),
  planSeriesSidecarSchema.parse({
    id: 2,
    series_id: 7,
    series_title: "Show",
    folder_path: "/tv/Show",
    kind: "poster",
    dst: "/tv/Show/poster.jpg",
    url: "u",
    status: "skipped",
  }),
  planSeriesSidecarSchema.parse({
    id: 3,
    series_id: 8,
    series_title: "Other",
    folder_path: "/tv/Other",
    kind: "season_poster",
    dst: "/tv/Other/season01-poster.jpg",
    url: "u",
    season: 1,
    status: "pending",
  }),
];

describe("SeriesSidecars", () => {
  it("groups files by series and shows statuses", () => {
    const wrapper = mount(SeriesSidecars, {
      props: { sidecars },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get('[data-testid="plan-series-sidecars"]').text()).toContain("剧集级产物");
    expect(wrapper.findAll('[data-testid="plan-series-group"]')).toHaveLength(2);
    expect(wrapper.text()).toContain("Show");
    expect(wrapper.text()).toContain("/tv/Show");
    expect(wrapper.text()).toContain("tvshow.nfo");
    expect(wrapper.text()).toContain("poster.jpg");
    expect(wrapper.text()).toContain("season01-poster.jpg");
    expect(wrapper.text()).toContain("已跳过");
  });

  it("renders nothing when there are no series sidecars", () => {
    const wrapper = mount(SeriesSidecars, {
      props: { sidecars: [] },
      global: { plugins: [i18n] },
    });
    expect(wrapper.find('[data-testid="plan-series-sidecars"]').exists()).toBe(false);
  });
});
```

Run: `cd frontend && pnpm test tests/component/series-sidecars.spec.ts`
Expected: FAIL —— 组件不存在。

- [ ] **Step 3: 实现 `SeriesSidecars.vue`**

```vue
<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import PathText from "@/components/base/PathText.vue";
import type { PlanSeriesSidecar } from "@/domain/plan";
import { planItemStatusLabelKey } from "@/lib/labels";

const props = defineProps<{ sidecars: PlanSeriesSidecar[] }>();
const { t } = useI18n();

const groups = computed(() => {
  const bySeries = new Map<number, { title: string; folder: string; files: PlanSeriesSidecar[] }>();
  for (const sidecar of props.sidecars) {
    const group = bySeries.get(sidecar.series_id);
    if (group) group.files.push(sidecar);
    else
      bySeries.set(sidecar.series_id, {
        title: sidecar.series_title,
        folder: sidecar.folder_path,
        files: [sidecar],
      });
  }
  return [...bySeries.values()];
});

function kindLabel(kind: PlanSeriesSidecar["kind"]): string {
  return t(`plan.seriesSidecars.kind.${kind}`);
}
</script>

<template>
  <section v-if="sidecars.length > 0" class="series-sidecars" data-testid="plan-series-sidecars">
    <header class="series-sidecars__header">
      <h3>{{ t("plan.seriesSidecars.title") }}</h3>
      <span>{{ t("plan.seriesSidecars.count", { count: sidecars.length }) }}</span>
    </header>
    <div
      v-for="group in groups"
      :key="group.folder"
      class="series-sidecars__group"
      data-testid="plan-series-group"
    >
      <div class="series-sidecars__group-head">
        <strong>{{ group.title }}</strong>
        <PathText :path="group.folder" />
      </div>
      <ul class="series-sidecars__files">
        <li
          v-for="file in group.files"
          :key="file.id"
          class="series-sidecars__file"
          data-testid="plan-series-file"
        >
          <span class="series-sidecars__kind">{{ kindLabel(file.kind) }}</span>
          <code>{{ file.dst.split("/").pop() }}</code>
          <span class="series-sidecars__status">{{
            t(planItemStatusLabelKey(file.status))
          }}</span>
        </li>
      </ul>
    </div>
  </section>
</template>
```

注意：`planItemStatusLabelKey` 的类型是 `PlanItemStatus`，包含 `undone`；剧集级状态没有 `undone`，但四个值都能被该类型接受。若 TypeScript 报错，改用本地映射 `plan.seriesSidecars.status.${file.status}`。

样式沿用台账的 `border: 1px solid var(--line); background: var(--surface-1);` 与间距变量。

- [ ] **Step 4: 接入计划详情页**

`PlanDetailPage.vue`：
```ts
import SeriesSidecars from "@/components/plans/SeriesSidecars.vue";
```
模板在 `<PlanSummaryBar :plan="plan" />` 与 `<PlanLedger ... />` 之间：
```vue
<SeriesSidecars :sidecars="plan.series_sidecars" />
```

`PlanSummaryBar.vue` 把 `planSidecarCounts(props.plan.items)` 改为 `planSidecarCounts(props.plan)`。

`SidecarChips.vue` 删除 `series_nfo` 分支与 `knownKeys` 中的 `series_nfo`。

- [ ] **Step 5: 增加 i18n 文案**

`frontend/src/i18n/zh-CN.json` 的 `plan` 下新增：

```json
"seriesSidecars": {
  "title": "剧集级产物",
  "count": "共 {count} 个文件",
  "kind": {
    "series_nfo": "剧集 NFO",
    "poster": "海报",
    "fanart": "背景图",
    "season_poster": "季海报"
  }
}
```

- [ ] **Step 6: 更新计划详情页测试 fixture**

`frontend/tests/component/plan-detail-page.spec.ts`：
- 条目 fixture 删除 `series_nfo` 与非 `thumb` 图片。
- 给 `plan` 增加 `series_sidecars`（至少一条 `series_nfo`）。
- 在第一个测试中追加：
  ```ts
  expect(wrapper.get('[data-testid="plan-series-sidecars"]').text()).toContain("剧集级产物");
  ```

Run: `cd frontend && pnpm test`
Expected: PASS。

- [ ] **Step 7: 类型检查与 lint**

Run: `cd frontend && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 8: 提交**

```bash
git add frontend/src/domain/plan.ts frontend/src/lib/plan.ts frontend/src/components/plans/SidecarChips.vue frontend/src/components/plans/PlanSummaryBar.vue frontend/src/components/plans/SeriesSidecars.vue frontend/src/pages/PlanDetailPage.vue frontend/src/i18n/zh-CN.json frontend/tests/component/sidecar-chips.spec.ts frontend/tests/component/plan-summary-bar.spec.ts frontend/tests/component/plan-detail-page.spec.ts frontend/tests/component/series-sidecars.spec.ts
git commit -m "feat(frontend): show plan-level series artifacts"
```

---

### Task 5: OpenAPI、端到端与视觉基线收尾

**Files:**
- Modify: `frontend/openapi.json`
- Modify: `frontend/src/api/schema.d.ts`
- Modify: `frontend/tests/e2e/screenshots/plan-ledger.png`（由 Playwright 重新生成）

**Interfaces:**
- Consumes: Task 2–4 的最终 API 与 UI。

- [ ] **Step 1: 同步 OpenAPI 产物**

Run: `cd frontend && pnpm openapi`
Expected: `openapi.json` 与 `src/api/schema.d.ts` 出现 `PlanSeriesSidecarOut` 与 `series_sidecars`。

- [ ] **Step 2: 校验 OpenAPI 无漂移**

Run: `cd frontend && pnpm check:openapi`
Expected: PASS（无 git diff）。

- [ ] **Step 3: 运行端到端测试**

Run: `cd frontend && pnpm e2e`
Expected: 除 `plan-ledger.png` 视觉比对外全部 PASS。确认失败仅因新增「剧集级产物」区块导致的截图差异。

- [ ] **Step 4: 更新视觉基线**

Run: `cd frontend && pnpm e2e --update-snapshots`
Expected: 重新生成 `tests/e2e/screenshots/plan-ledger.png`；再次运行 `pnpm e2e` 全部 PASS。

- [ ] **Step 5: 全量验证**

Run:
```bash
cd backend && uv run pytest && uv run ruff check . && uv run mypy app
cd ../frontend && pnpm test && pnpm typecheck && pnpm lint && pnpm build
```
Expected: 全部 PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/openapi.json frontend/src/api/schema.d.ts frontend/tests/e2e/screenshots/plan-ledger.png
git commit -m "chore(frontend): refresh OpenAPI and plan ledger baseline"
```

---

## Self-Review

**Spec coverage（ADR-0009 / GLOSSARY）：**
- 计划级分组与逐文件状态 → Task 1（表）、Task 2（模型/API）、Task 3（执行）。
- 旧 JSON 保留、代码不再解读 → Task 1 回填、Task 3 `_normalize_sidecars`。
- 执行按剧集分组、失败隔离与重试 → Task 3 Step 3–4。
- operations 代表条目锚点与撤销 → Task 3 Step 4 + 现有撤销测试。
- 台账只展示单集级产物、独立区块展示剧集级产物 → Task 4。
- 唯一目标路径计数 → Task 4 `planSidecarCounts`。
- 已存在文件跳过且不下载 → Task 3 `_upload_image` 预检 + 测试。

**Type consistency:** `NewSeriesSidecar` / `SeriesSidecar` / `PlanBuildResult` / `planSeriesSidecarSchema` / `PlanSeriesSidecar` 在任务间命名一致；`_upload_image` 返回值从 `None` 变为 `str`，Task 3 明确更新；`planSidecarCounts` 签名从 items 改为 plan，Task 4 同步更新调用点与测试。

**Open risk:** `planItemStatusLabelKey` 的参数类型是 `PlanItemStatus`；若 `PlanSeriesSidecarStatus` 赋值触发类型错误，按 Task 4 Step 3 的备注改用 `plan.seriesSidecars.status.*` 文案键。
