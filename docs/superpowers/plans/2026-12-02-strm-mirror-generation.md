# STRM 镜像生成 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 OpenList 源媒体库生成忠实布局的 STRM 镜像，支持本地/OpenList 两种目标、可选 NFO/图片、独立计划与安全对账/撤销。

**Architecture:** 新增独立的 `strm` 计划类型；镜像产物登记表驱动对账；复用现有 `plan` / `execute` / `undo` 任务类型、计划预览/确认/执行/撤销与 SSE；播放直链配置放在 OpenList 端点。

**Tech Stack:** Python 3.14、FastAPI 0.165、SQLAlchemy Core over SQLite（STRICT）、Alembic、Vue 3 + TypeScript + Pinia + Vue Query、Vitest。

**Spec:** [`docs/specs/2026-12-02-strm-mirror.md`](../../specs/2026-12-02-strm-mirror.md)

## Global Constraints

- Python 3.14；`ruff` line length 100，规则 `E,F,I,UP,B,SIM`；`mypy app` 严格模式。
- SQLite ≥ 3.51.3；所有表 `STRICT`；持久化只用原始 SQL + SQLAlchemy Core，无 ORM。
- `backend/app/adapters/db/schema.sql` 与 `docs/db/schema.sql` 必须逐字节相同。
- API 前缀 `/api/v1`，成功 `{"code":0,"data":...}`，错误 `{"code":<业务码>,"message":...,"detail":...}`；写操作必须校验 `X-CSRF-Token`。
- 路径一律 POSIX 绝对路径；比较使用 `app.domain.values.paths.path_key`（NFC + casefold + 分隔符归一化）。
- 仅 OpenList 源、仅 `tv` / `anime` 媒体库；电影库不开放。
- 默认零覆盖：只更新/删除 `strm_artifacts` 登记中的文件；未登记文件、被外部修改的登记文件一律跳过。
- STRM 计划始终人工确认，不受 `libraries.auto_execute` 影响。
- 前端文案全部走 i18n key，默认 `zh-CN`。
- 后端测试命令：`cd backend && uv run pytest`；前端：`cd frontend && pnpm test`。

## File Map

**后端新增**
- `backend/app/domain/values/strm.py` — STRM 写入开关与镜像配置值对象。
- `backend/app/domain/services/strm_url.py` — 播放直链构造。
- `backend/app/domain/services/strm_layout.py` — 忠实镜像路径映射。
- `backend/app/domain/services/strm_planner.py` — 期望产物计算。
- `backend/app/domain/services/strm_reconcile.py` — 登记/实际/期望三方对账。
- `backend/app/domain/models/strm_artifact.py` — 镜像产物实体。
- `backend/app/adapters/db/repositories/strm_artifacts.py` — 产物登记仓储。
- `backend/app/application/strm_plan_service.py` — 生成 STRM 计划。
- `backend/app/application/strm_execute_service.py` — 执行 STRM 计划。
- `backend/app/application/strm_undo_service.py` — 撤销 STRM 计划。
- `backend/app/application/file_writers.py` — 文本/图片上传的共享临时文件助手。
- `backend/migrations/versions/0005_strm_mirror.py` — 数据库迁移。

**后端修改**
- `backend/app/adapters/db/schema.sql`、`docs/db/schema.sql` — 新表/列/CHECK。
- `backend/app/domain/models/source.py`、`library.py`、`plan.py`
- `backend/app/adapters/db/repositories/source_endpoints.py`、`libraries.py`、`plans.py`
- `backend/app/application/source_service.py`、`library_service.py`、`task_service.py`、`execute_service.py`（共享上传助手）
- `backend/app/workers/runner.py`、`backend/app/main.py`
- `backend/app/api/schemas/sources.py`、`libraries.py`、`plans.py`、`enums.py`
- `backend/app/api/v1/sources.py`、`libraries.py`

**前端新增/修改**
- 修改 `frontend/src/domain/source.ts`、`library.ts`、`plan.ts`、`task.ts`
- 修改 `frontend/src/api/sources.ts`、`libraries.ts`
- 修改 `frontend/src/components/sources/SourceFormDrawer.vue`
- 修改 `frontend/src/components/libraries/LibrarySettingsDrawer.vue`
- 修改 `frontend/src/components/plans/{PlanLedger,LedgerRow,SidecarChips,PlanSummaryBar,PlanActionBar}.vue`
- 修改 `frontend/src/pages/{LibraryDetailPage,PlansPage,PlanDetailPage}.vue`
- 修改 `frontend/src/lib/{labels,plan}.ts`、`frontend/src/i18n/zh-CN.json`
- 修改 `frontend/src/api/schema.d.ts`（由 OpenAPI 重新生成，不手改）

---

## Review Focus

以下五类输入/失败模式最容易被实现漏掉，每个都在对应任务中有测试：

1. **目标路径被用户文件占用**：计划标冲突、执行跳过、用户文件字节不变（Task 5、Task 9）。
2. **登记文件被外部修改**：大小/修改时间与登记不一致时冲突，不覆盖、不删除（Task 5、Task 9、Task 10）。
3. **只读源库**：STRM 生成与执行照常；只读镜像目标在执行时拒绝（Task 9）。
4. **中文/空格/`#`/`?` 路径**：直链按段 URL 编码，`/d/` 与路径之间不出现双斜杠（Task 3）。
5. **配置变更与开关关闭**：有登记产物时改目标必须清理或解除登记；关开关删除对应产物；源未匹配时保留产物（Task 5、Task 7、Task 9）。

---

## Task 1: 数据库 schema 与迁移 0005

**Files:**
- Modify: `backend/app/adapters/db/schema.sql`
- Modify: `docs/db/schema.sql`
- Create: `backend/migrations/versions/0005_strm_mirror.py`
- Modify: `backend/tests/integration/test_migrations.py`
- Modify: `backend/tests/integration/test_database.py`
- Modify: `backend/tests/integration/test_entrypoint.py`

**Interfaces:**
- Consumes: 现有 `plans`、`plan_items`、`source_endpoints`、`libraries` DDL。
- Produces: `strm_artifacts` 表；`source_endpoints.strm_base_url`、`strm_url_template`；`libraries.strm_json`；`plans.kind='strm'`、`plans.mode in ('local_mirror','openlist_mirror')`、`plan_items.action='strm'`。

- [ ] **Step 1: 写失败的迁移测试**

在 `backend/tests/integration/test_migrations.py` 增加：

```python
def test_0005_adds_strm_schema_with_defaults(tmp_path: Path) -> None:
    database = tmp_path / "m.db"
    config = alembic_config(database)
    command.upgrade(config, "0004_library_execution_settings")
    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(source_endpoints)")}
        assert "strm_base_url" not in columns
        assert "strm_url_template" not in columns
    command.upgrade(config, "head")
    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(source_endpoints)")}
        assert {"strm_base_url", "strm_url_template"} <= columns
        library_columns = {row[1] for row in connection.execute("PRAGMA table_info(libraries)")}
        assert "strm_json" in library_columns
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='strm_artifacts'"
        ).fetchone()
        connection.execute(
            "INSERT INTO plans (library_id, kind, mode, status, summary_json, created_at_ms, updated_at_ms)"
            " VALUES (1, 'strm', 'local_mirror', 'draft', '{}', 1, 1)"
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO plans (library_id, kind, mode, status, summary_json, created_at_ms, updated_at_ms)"
                " VALUES (1, 'apply', 'not_a_mode', 'draft', '{}', 1, 1)"
            )
```

在升级 0005 前复用 `seed_legacy_plan(database)` 插入一条 archive 计划，升级后断言 `plans`/`plan_items` 的行数与内容不变，确认表重建保留数据。

同时更新既有计数断言：
- `test_migration_chain_matches_schema_sql`：`assert len(baseline) == 45  # 18 tables + 26 indexes + 1 view`。
- `test_initialize_applies_migration_chain`：`table_count == 19  # 18 application tables + alembic_version`。
- `test_database.py::test_initialize_creates_all_tables`：`len(names) == 18`、`strict == 18`。
- `test_entrypoint.py`：期望 `alembic_version == ("0005_strm_mirror",)`。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && uv run pytest tests/integration/test_migrations.py tests/integration/test_database.py tests/integration/test_entrypoint.py -v`
Expected: FAIL，新列/表不存在，计数断言不匹配。

- [ ] **Step 3: 修改两份 schema.sql**

在 `source_endpoints` 的 `row_version` 之后、表级 CHECK 之前加入：

```sql
    strm_base_url      TEXT,
    strm_url_template  TEXT,
```

在 `libraries` 的 `write_options_json` 之后、`UNIQUE`/`CHECK` 之前加入：

```sql
    strm_json              TEXT    NOT NULL DEFAULT '{}'
                           CHECK (json_valid(strm_json)),
```

把 `plans` 的两处 CHECK 改为：

```sql
    kind              TEXT    NOT NULL DEFAULT 'apply' CHECK (kind IN ('apply', 'undo', 'strm')),
    mode              TEXT    NOT NULL CHECK (mode IN ('rename_in_place', 'archive', 'local_mirror', 'openlist_mirror')),
```

把 `plan_items.action` 改为：

```sql
    action               TEXT    NOT NULL CHECK (action IN ('rename', 'archive', 'undo', 'strm')),
```

在 `plan_series_sidecars` 之后、`operations` 之前加入：

```sql
CREATE TABLE strm_artifacts (
    id              INTEGER PRIMARY KEY,
    library_id      INTEGER NOT NULL REFERENCES libraries(id) ON DELETE CASCADE,
    endpoint_id     INTEGER NOT NULL REFERENCES source_endpoints(id) ON DELETE CASCADE,
    series_id       INTEGER REFERENCES series(id) ON DELETE SET NULL,
    kind            TEXT    NOT NULL CHECK (kind IN ('strm','episode_nfo','series_nfo',
                                                      'poster','fanart','season_poster','thumb')),
    source_path     TEXT,
    dst_path        TEXT    NOT NULL,
    dst_path_key    TEXT    NOT NULL,
    content_sha256  TEXT,
    content_text    TEXT,
    source_url      TEXT,
    size_bytes      INTEGER CHECK (size_bytes IS NULL OR size_bytes >= 0),
    mtime_ms        INTEGER,
    state           TEXT    NOT NULL DEFAULT 'active'
                            CHECK (state IN ('active','unregistered','deleted')),
    created_at_ms   INTEGER NOT NULL,
    updated_at_ms   INTEGER NOT NULL,
    UNIQUE (library_id, dst_path_key)
) STRICT;
CREATE INDEX idx_strm_artifacts_library_kind ON strm_artifacts(library_id, kind);
CREATE INDEX idx_strm_artifacts_source ON strm_artifacts(source_path);
```

复制 `backend/app/adapters/db/schema.sql` 到 `docs/db/schema.sql`，确保逐字节相同。

- [ ] **Step 4: 实现迁移 0005**

`backend/migrations/versions/0005_strm_mirror.py`：

```python
revision = "0005_strm_mirror"
down_revision = "0004_library_execution_settings"
branch_labels = None
depends_on = None
```

`upgrade()` 依次执行：
1. `ALTER TABLE source_endpoints ADD COLUMN strm_base_url TEXT`
2. `ALTER TABLE source_endpoints ADD COLUMN strm_url_template TEXT`
3. `ALTER TABLE libraries ADD COLUMN strm_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(strm_json))`
4. 新建 `strm_artifacts` 与两个索引（DDL 与 schema.sql 完全一致）。
5. 用 SQLite 12-step 重建 `plans`：新建 `plans_new`（完整 DDL，仅 `kind`/`mode` CHECK 变化），`INSERT INTO plans_new SELECT * FROM plans`，`DROP TABLE plans`，`ALTER TABLE plans_new RENAME TO plans`，重建 `idx_plans_library_created`、`idx_plans_status`。
6. 同样重建 `plan_items`（完整 DDL，仅 `action` CHECK 变化），重建 `idx_plan_items_plan_status`、`idx_plan_items_media`。

注意：Alembic 的 SQLite 连接默认 `foreign_keys=OFF`，重建期间不要开启 FK；迁移前后不要改动其他表。

在 `test_migrations.py` 的 `_normalize_sql` 中增加一行，消除重建后 SQLite 给表名加双引号的差异：

```python
return " ".join(sql.replace('"', "").split())
```

`downgrade()`：先删除 STRM 数据（`DELETE FROM operations WHERE plan_id IN (SELECT id FROM plans WHERE kind='strm')`，再删 `plan_items`/`plans`），删除 `strm_artifacts`，`ALTER TABLE ... DROP COLUMN` 移除三列，最后用旧 CHECK 重建 `plans`/`plan_items`。

- [ ] **Step 5: 运行迁移测试确认通过**

Run: `cd backend && uv run pytest tests/integration/test_migrations.py tests/integration/test_database.py tests/integration/test_entrypoint.py -v`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add backend/app/adapters/db/schema.sql docs/db/schema.sql \
  backend/migrations/versions/0005_strm_mirror.py \
  backend/tests/integration/test_migrations.py \
  backend/tests/integration/test_database.py \
  backend/tests/integration/test_entrypoint.py
git commit -m "feat: add strm mirror schema and migration"
```

---

## Task 2: 持久化模型与仓储

**Files:**
- Create: `backend/app/domain/models/strm_artifact.py`
- Modify: `backend/app/domain/models/source.py`
- Modify: `backend/app/domain/models/library.py`
- Modify: `backend/app/domain/models/plan.py`
- Create: `backend/app/adapters/db/repositories/strm_artifacts.py`
- Modify: `backend/app/adapters/db/repositories/source_endpoints.py`
- Modify: `backend/app/adapters/db/repositories/libraries.py`
- Modify: `backend/app/adapters/db/repositories/plans.py`
- Test: `backend/tests/integration/test_strm_artifacts_repo.py`

**Interfaces:**
- Consumes: Task 1 的表/列。
- Produces:
  - `SourceEndpoint.strm_base_url: str | None = None`、`strm_url_template: str | None = None`（尾部默认字段）
  - `Library.strm: dict[str, object]`
  - `PlanItem.media_file_id: int`（保持非空）、`NewPlanItem` 不变
  - `StrmArtifact`
  - `StrmArtifactRepository`
  - `PlanRepository.update_item_sidecars(item_id: int, sidecars: dict[str, object], now_ms: int) -> None`
  - `LibraryRepository.update_strm(library_id: int, strm: dict[str, object], now_ms: int) -> Library`

- [ ] **Step 1: 写失败的仓储测试**

```python
def test_upsert_strm_artifact_is_idempotent(admin_client, media_root) -> None:
    source = create_local_source(admin_client, media_root)
    library = create_library(admin_client, source["id"], media_root / "tv")
    repo = StrmArtifactRepository(admin_client.app.state.database)
    first = repo.upsert(
        library_id=library["id"], endpoint_id=source["id"], series_id=None,
        kind="strm", source_path="/media/tv/Show/01.mkv",
        dst_path="/mirror/Show/01.strm", content_sha256="h1",
        content_text="http://nas/d/1\n", source_url=None,
        size_bytes=5, mtime_ms=1000, state="active", now_ms=1000,
    )
    second = repo.upsert(
        library_id=library["id"], endpoint_id=source["id"], series_id=None,
        kind="strm", source_path="/media/tv/Show/01.mkv",
        dst_path="/mirror/Show/01.strm", content_sha256="h2",
        content_text="http://nas/d/2\n", source_url=None,
        size_bytes=6, mtime_ms=2000, state="active", now_ms=2000,
    )
    assert second.id == first.id
    rows = repo.list_by_library(library["id"])
    assert len(rows) == 1
    assert rows[0].content_sha256 == "h2"
    assert repo.count_active_by_library(library["id"]) == 1
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/integration/test_strm_artifacts_repo.py -v`
Expected: FAIL with `ModuleNotFoundError` / missing signatures.

- [ ] **Step 3: 实现领域模型**

`backend/app/domain/models/strm_artifact.py`：

```python
@dataclass(frozen=True, slots=True)
class StrmArtifact:
    id: int
    library_id: int
    endpoint_id: int
    series_id: int | None
    kind: str
    source_path: str | None
    dst_path: str
    content_sha256: str | None
    content_text: str | None
    source_url: str | None
    size_bytes: int | None
    mtime_ms: int | None
    state: str
    created_at_ms: int
    updated_at_ms: int
```

`source.py` 在末尾增加 `strm_base_url: str | None = None` 与 `strm_url_template: str | None = None`（带默认值，避免破坏现有构造）；`library.py` 增加 `strm: dict[str, object] = field(default_factory=dict)`。

- [ ] **Step 4: 实现仓储**

`StrmArtifactRepository` 使用 `path_key(dst_path)` 计算 `dst_path_key`，`upsert` 用 `ON CONFLICT(library_id, dst_path_key) DO UPDATE`。方法：

```python
def list_by_library(self, library_id: int, *, states: list[str] | None = None) -> list[StrmArtifact]
def get_by_dst(self, library_id: int, dst_path: str) -> StrmArtifact | None
def upsert(self, *, library_id, endpoint_id, series_id, kind, source_path, dst_path,
           content_sha256, content_text, source_url, size_bytes, mtime_ms,
           state, now_ms) -> StrmArtifact
def update_content(self, artifact_id: int, *, content_sha256, content_text, source_url,
                   size_bytes, mtime_ms, now_ms) -> None
def set_state(self, artifact_id: int, state: str, now_ms: int) -> None
def mark_unregistered(self, library_id: int, now_ms: int) -> int
def count_active_by_library(self, library_id: int) -> int
def delete_by_library(self, library_id: int) -> None
```

在 `source_endpoints.py` 的 `_SELECT`、`_to_source`、`create`、`update_basic`、`RETURNING` 中加入两列；在 `libraries.py` 的 `_SELECT`、`_to_library`、`create`、`update` 中加入 `strm_json`（读 `json.loads`，写 `json.dumps`，默认 `{}`）。

在 `plans.py` 增加：

```python
def update_item_sidecars(self, item_id: int, sidecars: dict[str, object], now_ms: int) -> None:
    # UPDATE plan_items SET sidecar_json = :sidecar_json, updated_at_ms = :now
```

在 `libraries.py` 增加：

```python
def update_strm(self, library_id: int, strm: dict[str, object], now_ms: int) -> Library:
    # UPDATE libraries SET strm_json = :strm_json, updated_at_ms = :now,
    #        row_version = row_version + 1 WHERE id = :id RETURNING ...
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd backend && uv run pytest tests/integration/test_strm_artifacts_repo.py tests/integration/test_database.py -v`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add backend/app/domain/models backend/app/adapters/db/repositories \
  backend/tests/integration/test_strm_artifacts_repo.py
git commit -m "feat: persist strm mirror configuration and artifacts"
```

---

## Task 3: STRM 值对象与播放直链

**Files:**
- Create: `backend/app/domain/values/strm.py`
- Create: `backend/app/domain/services/strm_url.py`
- Test: `backend/tests/unit/test_strm_config.py`
- Test: `backend/tests/unit/test_strm_url.py`

**Interfaces:**
- Produces:
  - `StrmWriteOptions(nfo=True, poster=True, fanart=False, season_poster=False, thumb=False)`
  - `DEFAULT_STRM_WRITE_OPTIONS`
  - `resolve_strm_write_options(raw) -> StrmWriteOptions`
  - `compact_strm_write_options(options) -> dict[str, object]`
  - `strm_write_options_payload(options) -> dict[str, object]`
  - `StrmMirrorConfig(mode, endpoint_id, root_path, write_options)`
  - `resolve_strm_mirror_config(raw) -> StrmMirrorConfig | None`
  - `compact_strm_mirror_config(config) -> dict[str, object]`
  - `build_play_url(*, base_url: str, url_template: str | None, source_path: str) -> str`

- [ ] **Step 1: 写失败的 URL 测试**

```python
def test_default_template_encodes_each_path_segment() -> None:
    url = build_play_url(
        base_url="http://nas:5244/",
        url_template=None,
        source_path="/云盘/剧 集/01#1?.mkv",
    )
    assert url == "http://nas:5244/d/%E4%BA%91%E7%9B%98/%E5%89%A7%20%E9%9B%86/01%231%3F.mkv"

def test_custom_template_and_rejects_unknown_placeholder() -> None:
    assert build_play_url(
        base_url="https://media.example.com/openlist",
        url_template="{base}/d/{path}?download=1",
        source_path="/a/b.mkv",
    ) == "https://media.example.com/openlist/d/a/b.mkv?download=1"
    with pytest.raises(ValueError, match="未知占位符"):
        build_play_url(base_url="http://nas", url_template="{base}/{nope}", source_path="/a.mkv")

def test_rejects_non_http_and_missing_path_placeholder() -> None:
    with pytest.raises(ValueError):
        build_play_url(base_url="ftp://nas", url_template=None, source_path="/a.mkv")
    with pytest.raises(ValueError, match="必须包含"):
        build_play_url(base_url="http://nas", url_template="{base}/d", source_path="/a.mkv")
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/unit/test_strm_url.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: 实现值对象与 URL 构造**

`build_play_url`：
- `base_url.rstrip("/")`；必须 `http://` 或 `https://`。
- `source_path` 必须以 `/` 开头；按 `/` 分段，`urllib.parse.quote(segment, safe="")`，去掉前导空段。
- 模板默认 `"{base}/d/{path}"`；替换 `{base}`、`{path}`；出现其他 `{...}` 抛 `ValueError("未知占位符: ...")`；模板不含 `{path}` 抛 `ValueError("URL 模板必须包含 {path}")`。
- 最终结果必须 `http(s)`。

`StrmMirrorConfig` 校验：`mode in {"local_mirror","openlist_mirror"}`、`endpoint_id > 0`、`root_path` 以 `/` 开头。`compact_strm_mirror_config(None)` 返回 `{}`。

- [ ] **Step 4: 写/运行配置测试**

```python
def test_strm_write_options_defaults_and_compact() -> None:
    assert resolve_strm_write_options(None) == DEFAULT_STRM_WRITE_OPTIONS
    options = StrmWriteOptions(nfo=False, poster=True, fanart=True)
    assert compact_strm_write_options(options) == {"nfo": False, "fanart": True}
    assert strm_write_options_payload(options)["poster"] is True
```

Run: `cd backend && uv run pytest tests/unit/test_strm_config.py tests/unit/test_strm_url.py -v`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add backend/app/domain/values/strm.py backend/app/domain/services/strm_url.py \
  backend/tests/unit/test_strm_config.py backend/tests/unit/test_strm_url.py
git commit -m "feat: add strm config and play url builder"
```

---

## Task 4: 忠实镜像布局与期望产物

**Files:**
- Create: `backend/app/domain/services/strm_layout.py`
- Create: `backend/app/domain/services/strm_planner.py`
- Modify: `backend/app/domain/services/nfo_builder.py`
- Modify: `backend/app/application/execute_service.py`（改为复用共享的 episode entries helper）
- Test: `backend/tests/unit/test_strm_layout.py`
- Test: `backend/tests/unit/test_strm_planner.py`

**Interfaces:**
- Produces:
  - `relative_inside(root: str, path: str) -> str`
  - `strm_dst(mirror_root: str, library_root: str, source_path: str) -> str`
  - `series_folder_dst(mirror_root: str, library_root: str, series_folder: str) -> str | None`
  - `episode_entries_for_range(series, seasons, episodes, hint, season_number, episode_start, episode_end) -> list[EpisodeNfoEntry]`
  - `build_episode_nfo(series, entries, *, thumb_name: str | None = None)`（`thumb_name` 非空时 `<thumb>` 写本地文件名）
  - `StrmArtifactSpec(kind, dst_path, source_path, series_id, media_file_id, content_text=None, source_url=None)`
  - `expected_artifacts(*, library, config, base_url, url_template, series, media_files, seasons_by_series, episodes_by_series) -> list[StrmArtifactSpec]`

- [ ] **Step 1: 写失败的布局测试**

```python
def test_strm_dst_keeps_source_tree_and_changes_extension() -> None:
    assert strm_dst("/mirror/tv", "/media/tv", "/media/tv/Show/Season 01/01.mkv") == \
        "/mirror/tv/Show/Season 01/01.strm"

def test_strm_dst_rejects_outside_root() -> None:
    with pytest.raises(ValueError):
        strm_dst("/mirror/tv", "/media/tv", "/media/other/01.mkv")

def test_series_folder_dst_skips_library_root() -> None:
    assert series_folder_dst("/mirror/tv", "/media/tv", "/media/tv/Show") == "/mirror/tv/Show"
    assert series_folder_dst("/mirror/tv", "/media/tv", "/media/tv") is None
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/unit/test_strm_layout.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: 实现布局函数**

使用 `PurePosixPath`；先 `unicodedata.normalize("NFC", ...)`，拒绝 `..`。`relative_inside` 校验 `path == root` 或以 `root + "/"` 开头；`strm_dst` 用 `PurePosixPath(relative).with_suffix(".strm")` 并拼回镜像根。

- [ ] **Step 4: 提取 episode entries helper**

在 `nfo_builder.py` 增加 `episode_entries_for_range`，把 `ExecuteService._episode_entries` 的现有逻辑搬进去；`ExecuteService._episode_entries` 改为调用它（保持现有测试通过）。

- [ ] **Step 5: 写失败的期望产物测试**

```python
def test_expected_artifacts_for_tv_series() -> None:
    library = make_library(root="/media/tv")
    config = StrmMirrorConfig("local_mirror", 2, "/mirror/tv", StrmWriteOptions())
    series = make_series(folder_path="/media/tv/Show")
    media = make_media_file(1, season=1, parent="/media/tv/Show/Season 01", path="/media/tv/Show/Season 01/01.mkv")
    specs = expected_artifacts(
        library=library, config=config, base_url="http://nas:5244", url_template=None,
        series=[series], media_files=[media],
        seasons_by_series={series.id: [make_season(1)]},
        episodes_by_series={series.id: [make_episode(1, title="Pilot")]},
    )
    kinds = {spec.kind for spec in specs}
    assert kinds == {"strm", "episode_nfo", "series_nfo", "poster"}
    strm = next(spec for spec in specs if spec.kind == "strm")
    assert strm.dst_path == "/mirror/tv/Show/Season 01/01.strm"
    assert strm.content_text == "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
```

再补：多集 `S01E01-E02` 只产生一个 `.strm`；松散文件（父目录 == 库根）不产生剧集级产物；`StrmWriteOptions(nfo=False, poster=False, fanart=False, season_poster=False, thumb=False)` 只产生 `.strm`；未匹配剧集被排除；开启 `fanart` / `season_poster` / `thumb` 且对应 URL 存在时生成这三类产物；开启 `thumb` 时，分集 NFO 的 `<thumb>` 为 `01-thumb.jpg` 而不是远程 `still_url`。

如果现有 `tests/unit/test_task_progress.py` 的 `make_media_file` 没有 `path` 关键字，先给它加上 `path: str | None = None`（默认由 `parent/name` 拼出），再在测试中使用。

- [ ] **Step 6: 实现 `expected_artifacts`**

规则：
- 只处理 `index_state == "active"`、`parse_state in {"parsed","manual"}`、`series.match_state in {"matched","locked"}` 的文件。
- `strm` 永远生成；`content_text = build_play_url(...) + "\n"`。
- `episode_nfo`：`read_strm_options.nfo` 时，用 `episode_entries_for_range` + `build_episode_nfo`；若 `thumb` 开启且 `still_url` 存在，传入 `thumb_name=f"{strm_stem}-thumb.jpg"`，让 NFO 引用本地缩略图。
- `thumb`：`read_strm_options.thumb` 且 episode `still_url` 存在时生成，`source_url=still_url`。
- 剧集级：`series.folder_path` 经 `series_folder_dst` 得到镜像剧集目录；`None` 时跳过。
  - `series_nfo`：`build_tvshow_nfo(..., poster=options.poster and bool(series.poster_url), fanart=options.fanart and bool(series.fanart_url))`。
  - `poster` / `fanart`：对应 URL 存在时生成。
  - `season_poster`：`options.season_poster` 且该季 `poster_url` 存在时，dst 为 `season{NN:02d}-poster.jpg`，放在该季对应的镜像季目录（取源文件中季号匹配的目录）或剧集目录。
  - 同一剧集按 `path_key(dst_path)` 去重。
- 剧集级产物的 `media_file_id` 取该剧集最小可执行媒体文件 id；`series_id` 必填。

- [ ] **Step 7: 运行测试确认通过**

Run: `cd backend && uv run pytest tests/unit/test_strm_layout.py tests/unit/test_strm_planner.py tests/unit/test_nfo_builder.py -v`
Expected: PASS。

- [ ] **Step 8: 提交**

```bash
git add backend/app/domain/services/strm_layout.py backend/app/domain/services/strm_planner.py \
  backend/app/domain/services/nfo_builder.py backend/app/application/execute_service.py \
  backend/tests/unit/test_strm_layout.py backend/tests/unit/test_strm_planner.py
git commit -m "feat: build expected strm mirror artifacts"
```

---

## Task 5: 三方对账（期望 / 登记 / 实际）

**Files:**
- Create: `backend/app/domain/services/strm_reconcile.py`
- Test: `backend/tests/unit/test_strm_reconcile.py`

**Interfaces:**
- Consumes: `StrmArtifactSpec`、`StrmArtifact`、`StrmWriteOptions`。
- Produces:
  - `StrmActualFile(path, size_bytes, mtime_ms)`
  - `StrmChange(kind, change, dst_path, source_path, media_file_id, content_text=None, source_url=None, previous_content=None, previous_sha256=None, previous_size_bytes=None, previous_mtime_ms=None, reason=None)`
  - `plan_changes(*, expected, registered, actual, media_files_by_path, series_by_id, eligible_series_ids, active_series_ids, representative_media_file_by_series, write_options, force_delete: bool = False) -> list[StrmChange]`
  - `text_sha256(text: str) -> str`

- [ ] **Step 1: 写失败的对账测试**

```python
from app.domain.values.paths import path_key

def make_spec(**overrides) -> StrmArtifactSpec:
    values = dict(kind="strm", dst_path="/mirror/Show/01.strm", source_path=None,
                  series_id=None, media_file_id=1, content_text="u\n", source_url=None)
    values.update(overrides)
    return StrmArtifactSpec(**values)

def test_creates_missing_and_conflicts_on_user_file() -> None:
    expected = [make_spec()]
    changes = plan_changes(
        expected=expected, registered=[], actual={},
        media_files_by_path={}, series_by_id={},
        eligible_series_ids=set(), active_series_ids=set(),
        representative_media_file_by_series={}, write_options=StrmWriteOptions(),
        force_delete=False,
    )
    assert [(c.kind, c.change) for c in changes] == [("strm", "create")]

    changes = plan_changes(
        expected=expected, registered=[],
        actual={path_key("/mirror/Show/01.strm"): StrmActualFile("/mirror/Show/01.strm", 3, 10)},
        media_files_by_path={}, series_by_id={}, eligible_series_ids=set(),
        active_series_ids=set(), representative_media_file_by_series={},
        write_options=StrmWriteOptions(), force_delete=False,
    )
    assert changes[0].change == "conflict"
    assert "非本工具" in (changes[0].reason or "")
```

再补用例：已登记同内容 → 无 change；URL 变化 → `update` 且带 `previous_content`；登记文件大小/时间漂移 → `conflict`；源 `missing` → `delete`；源 active 但未匹配 → 保留（无 change）；关 NFO 开关 → `delete`；剧集级产物在剧集仍有 active 文件时保留；登记文件实际不存在 → `create`；`force_delete=True` 时所有 active 登记都转 `delete`。

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/unit/test_strm_reconcile.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: 实现 `plan_changes`**

先按 `path_key(dst_path)` 索引 `registered` 与 `actual`。对每个 `expected`：
- 找同 dst 登记：
  - 实际不存在 → `create`。
  - 文本产物：实际 size/mtime 与登记不一致 → `conflict`；`.strm` 内容哈希不同 → `update`；NFO 内容不同 → 无 change（只创建）。
  - 图片：实际 size/mtime 不一致 → `conflict`；`source_url` 不同 → 无 change。
  - 相同 → 无 change。
- 无登记：实际存在 → `conflict`（“目标已存在且非本工具管理”）；否则 `create`。
记录已匹配的登记 id。

再处理未匹配的 active 登记：
- 可选产物 kind 不在 `write_options` 启用集合 → `delete`。
- episode 级：`source_path` 经 `path_key` 查 `media_files_by_path`；不存在或 `index_state in {"missing","removed"}` → `delete`；存在但系列未匹配 → 保留；存在且匹配但不在 expected（路径变化）→ `delete`。
- series 级：`series_id` 不在 `series_by_id` → `delete`；不在 `active_series_ids` → `delete`；在 `active_series_ids` 但不在 `eligible_series_ids` → 保留；否则 `delete`。
- `delete` 的 `content_text`/`source_url` 填登记的当前内容（供撤销重建），`previous_content`/`previous_sha256`/`previous_size_bytes`/`previous_mtime_ms` 也来自登记（供执行前校验）。`force_delete=True` 时跳过上述原因判断，所有 active 登记直接转 `delete`（用于清理计划）。

`update` 的 `previous_content`/`previous_sha256` 来自登记；`media_file_id` 用 expected 的 owner；series 级用 `representative_media_file_by_series[series_id]`，没有则跳过并产生 `conflict`（“无法定位所属媒体文件”）。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd backend && uv run pytest tests/unit/test_strm_reconcile.py -v`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add backend/app/domain/services/strm_reconcile.py backend/tests/unit/test_strm_reconcile.py
git commit -m "feat: reconcile strm mirror artifacts safely"
```

---

## Task 6: 源端点 STRM 直链配置与测试

**Files:**
- Modify: `backend/app/api/schemas/sources.py`
- Modify: `backend/app/application/source_service.py`
- Modify: `backend/app/api/v1/sources.py`
- Test: `backend/tests/api/test_strm_source_config.py`

**Interfaces:**
- Consumes: `SourceEndpoint.strm_base_url` / `strm_url_template`（Task 2）、`build_play_url`（Task 3）。
- Produces:
  - `SourceCreate` / `SourceUpdate` 增加 `strm_base_url: str | None`、`strm_url_template: str | None`
  - `SourceOut` 增加同名字段
  - `POST /api/v1/sources/{source_id}/strm-test`，body `StrmTestRequest{path: str}`，返回 `StrmTestOut{url, reachable, status_code, error}`
  - `SourceService.create(..., strm_base_url=None, strm_url_template=None)`
  - `SourceService.update(..., strm_base_url=None, strm_url_template=None)`
  - `SourceService.test_strm_url(source_id: int, path: str) -> StrmUrlTestResult`

- [ ] **Step 1: 写失败的 API 测试**

```python
@respx.mock
def test_openlist_source_accepts_strm_config_and_tests_url(admin_client) -> None:
    source = admin_client.post("/api/v1/sources", json={
        "name": "nas", "type": "openlist", "base_url": "http://nas:5244",
        "auth_mode": "token", "token": "jwt",
    }).json()["data"]
    route = respx.head("http://nas:5244/d/media/tv/Show%2001.mkv").mock(
        return_value=httpx.Response(200)
    )
    response = admin_client.patch(f"/api/v1/sources/{source['id']}", json={
        "strm_base_url": "http://nas:5244",
        "strm_url_template": "{base}/d/{path}",
    })
    assert response.status_code == 200
    assert response.json()["data"]["strm_url_template"] == "{base}/d/{path}"
    tested = admin_client.post(f"/api/v1/sources/{source['id']}/strm-test", json={
        "path": "/media/tv/Show 01.mkv",
    })
    assert tested.json()["data"]["reachable"] is True
    assert route.called

def test_local_source_rejects_strm_config(admin_client, media_root) -> None:
    source = create_local_source(admin_client, media_root)
    response = admin_client.patch(f"/api/v1/sources/{source['id']}", json={
        "strm_base_url": "http://nas:5244",
    })
    assert response.status_code == 400
    assert response.json()["code"] == 40001

def test_template_must_contain_path_placeholder(admin_client) -> None:
    source = admin_client.post("/api/v1/sources", json={
        "name": "nas", "type": "openlist", "base_url": "http://nas:5244",
        "auth_mode": "token", "token": "jwt",
    }).json()["data"]
    response = admin_client.patch(f"/api/v1/sources/{source['id']}", json={
        "strm_url_template": "{base}/d",
    })
    assert response.status_code == 400
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/api/test_strm_source_config.py -v`
Expected: FAIL，字段/路由不存在。

- [ ] **Step 3: 实现 schema 与 service**

- `SourceCreate` / `SourceUpdate` 增加可选字段；`SourceOut` 增加两个字段。
- `SourceService.create/update` 接收并校验：只有 `type == "openlist"` 允许；`strm_base_url` 必须 http(s)；`strm_url_template` 必须含 `{path}` 且无未知占位符；空字符串转 `None`。
- `test_strm_url`：
  - 取 source；必须 OpenList；`base = strm_base_url or base_url`。
  - `build_play_url(base_url=base, url_template=strm_url_template, source_path=path)`。
  - `httpx.Client(timeout=10.0, follow_redirects=False)`；先 `HEAD`；若状态 405/501 或异常，再 `GET` 带 `Range: bytes=0-0`。
  - 返回 `StrmUrlTestResult(url, reachable=200 <= status < 400, status_code, error)`；不读取响应体。
- 路由 `POST /sources/{source_id}/strm-test` 使用 `CsrfDep`、`get_source_service`。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd backend && uv run pytest tests/api/test_strm_source_config.py tests/api/test_sources.py -v`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add backend/app/api/schemas/sources.py backend/app/application/source_service.py \
  backend/app/api/v1/sources.py backend/tests/api/test_strm_source_config.py
git commit -m "feat: add openlist strm url configuration and test"
```

---

## Task 7: 媒体库 STRM 配置

**Files:**
- Modify: `backend/app/api/schemas/libraries.py`
- Modify: `backend/app/application/library_service.py`
- Modify: `backend/app/application/source_service.py`（端点镜像目标引用检查）
- Modify: `backend/app/api/v1/libraries.py`
- Modify: `backend/app/main.py`（构造 `StrmArtifactRepository`，传给 `LibraryService`）
- Test: `backend/tests/api/test_strm_library_config.py`

**Interfaces:**
- Consumes: `StrmMirrorConfig`、`StrmArtifactRepository`、`path_key`。
- Produces:
  - `LibraryStrmConfigBody`、`LibraryStrmUpdate`、`LibraryStrmOut`
  - `LibraryService.get_strm(library_id) -> tuple[StrmMirrorConfig, int] | None`
  - `LibraryService.update_strm(library_id, config, *, keep_old_artifacts=False) -> Library`
  - `LibraryService.clear_strm(library_id, *, keep_old_artifacts=False) -> Library`
  - `LibraryService.delete(library_id, *, keep_old_artifacts=False) -> None`
  - `SourceService.delete` 拒绝删除被库的 STRM 配置引用的端点
  - `GET/PUT/DELETE /api/v1/libraries/{id}/strm`

- [ ] **Step 1: 写失败的 API 测试**

```python
def test_configure_local_mirror_for_openlist_library(admin_client, media_root, tmp_path) -> None:
    openlist = admin_client.post("/api/v1/sources", json={
        "name": "nas", "type": "openlist", "base_url": "http://nas:5244",
        "auth_mode": "token", "token": "jwt",
    }).json()["data"]
    (tmp_path / "mirror-root").mkdir()
    mirror = create_local_source(admin_client, tmp_path / "mirror-root")
    library = create_library(admin_client, openlist["id"], tmp_path / "openlist-tv")
    response = admin_client.put(f"/api/v1/libraries/{library['id']}/strm", json={
        "mode": "local_mirror", "endpoint_id": mirror["id"],
        "root_path": str(tmp_path / "mirror-root" / "tv"),
        "write_options": {"nfo": True, "poster": True},
    })
    assert response.status_code == 200
    assert response.json()["data"]["strm"]["mode"] == "local_mirror"
    assert admin_client.get(
        f"/api/v1/libraries/{library['id']}/strm"
    ).json()["data"]["root_path"].endswith("/tv")
```

再补：本地源库 → 400；电影库 → 400；目标端点类型不匹配 → 400；镜像根与库根重叠 → 409；有登记产物时改目标 → 409；`keep_old_artifacts=true` → 200 且登记变为 `unregistered`；清除配置同样受保护；缺 CSRF → 403。

删除保护：
- 用 `StrmArtifactRepository.upsert` 直接插入一条 active 登记，`DELETE /api/v1/libraries/{id}` → 409；`DELETE ...?keep_old_artifacts=true` → 200，登记行被删除、文件不受影响。
- 把某本地端点配置为库的镜像目标后，`DELETE /api/v1/sources/{mirror_id}` → 409，错误信息含镜像目标引用；从库配置移除该目标后可删除。

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/api/test_strm_library_config.py -v`
Expected: FAIL，路由/字段不存在。

- [ ] **Step 3: 实现 schema**

```python
class LibraryStrmWriteOptions(OmitNoneModel):
    nfo: bool | None = None
    poster: bool | None = None
    fanart: bool | None = None
    season_poster: bool | None = None
    thumb: bool | None = None

class LibraryStrmConfigBody(BaseModel):
    mode: Literal["local_mirror", "openlist_mirror"]
    endpoint_id: int
    root_path: str
    write_options: LibraryStrmWriteOptions = Field(default_factory=LibraryStrmWriteOptions)

class LibraryStrmUpdate(BaseModel):
    config: LibraryStrmConfigBody
    keep_old_artifacts: bool = False

class LibraryStrmOut(BaseModel):
    mode: Literal["local_mirror", "openlist_mirror"]
    endpoint_id: int
    root_path: str
    write_options: dict[str, object]
    artifact_count: int
```

`LibraryOut` 增加 `strm: LibraryStrmOut | None`（由 `_library_out` 组装；没有配置时 `None`）。

- [ ] **Step 4: 实现 `LibraryService` 方法**

`__init__(self, sources, libraries, stats, artifacts)`。

`update_strm` 校验：
- library 存在；`media_type in {"tv","anime"}`；源端点 `type == "openlist"`。
- 目标端点存在；`local_mirror` → `type == "local"`，`openlist_mirror` → `type == "openlist"`。
- `root_path` 以 `/` 开头；本地目标必须位于 `base_path` 内（`PurePosixPath.relative_to`）；拒绝 `..`。
- 与目标端点上所有库根、所有其他库的 STRM 根做 `path_key` 前缀重叠检查；冲突抛 `LibraryRootOverlap("镜像根与已有路径重叠")`。
- 目标变化（`mode`/`endpoint_id`/`root_path` 任一不同）且有 `artifact_count > 0`：
  - `keep_old_artifacts` 为真 → `artifacts.mark_unregistered(library_id, now)`；
  - 否则抛 `Conflict("请先清理当前镜像，或选择保留旧文件并解除登记")`。
- 写入 `libraries.strm_json`（`compact_strm_mirror_config`），通过 Task 2 的 `LibraryRepository.update_strm`。
- `clear_strm` 同理，写入 `{}`；有产物且不允许保留时冲突。

路由：`GET` 返回 `ApiResponse[LibraryStrmOut | None]`；`PUT` 与 `DELETE` 均返回 `ApiResponse[LibraryOut]`。`DELETE` 的 `keep_old_artifacts` 用 query 参数。

删除保护：
- `LibraryService.delete(library_id, *, keep_old_artifacts=False)`：`count_active_by_library > 0` 且未允许保留 → `Conflict("请先清理镜像，或选择保留旧文件并解除登记")`；允许保留时直接删除库，`strm_artifacts` 的 `ON DELETE CASCADE` 清理登记行，文件保留。
- `SourceService.delete(endpoint_id)`：若任一 `libraries.get(id).strm["endpoint_id"] == endpoint_id` → `Conflict("端点仍被媒体库用作 STRM 镜像目标")`；其余沿用现有库引用检查。
- `DELETE /api/v1/libraries/{library_id}` 增加 query 参数 `keep_old_artifacts: bool = False`。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd backend && uv run pytest tests/api/test_strm_library_config.py tests/api/test_libraries.py -v`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add backend/app/api/schemas/libraries.py backend/app/application/library_service.py \
  backend/app/api/v1/libraries.py backend/app/main.py \
  backend/tests/api/test_strm_library_config.py
git commit -m "feat: add library strm mirror configuration"
```

---

## Task 8: 生成 STRM 计划

**Files:**
- Create: `backend/app/application/strm_plan_service.py`
- Modify: `backend/app/application/task_service.py`
- Modify: `backend/app/workers/runner.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/api/schemas/libraries.py`（`StrmPlanCreateRequest`）
- Modify: `backend/app/api/v1/libraries.py`
- Test: `backend/tests/api/test_strm_plans.py`

**Interfaces:**
- Consumes: Task 4 `expected_artifacts`、Task 5 `plan_changes`、`StrmArtifactRepository`、`StorageFactory`。
- Produces:
  - `StrmPlanService.build(library_id, progress=None, series_ids=None, cleanup=False) -> Plan`
  - `TaskService.enqueue_strm_plan(library_id, series_ids=None) -> Task`
  - `TaskService.enqueue_strm_cleanup(library_id) -> Task`
  - `POST /api/v1/libraries/{id}/strm-plans`
  - `POST /api/v1/libraries/{id}/strm/cleanup-plans`
  - `plans.kind='strm'`，`mode in ('local_mirror','openlist_mirror')`，`plan_items.action='strm'`

- [ ] **Step 1: 写失败的 API 测试**

在 `tests/api/test_strm_plans.py` 增加辅助：

```python
def seed_openlist_library(client, tmp_path, *, matched=True):
    # POST /sources (openlist, base_url http://nas:5244, token) + POST /libraries (root_path "/media/tv")
    # tmp_path/"mirror-root" 建目录，create_local_source -> mirror
    # 用 client.app.state.series_repository.upsert + update_match("tmdb","1","locked",1.0)
    # 用 replace_metadata 写入 title="Show"、parsed_year=2008、poster_url/fanart_url
    # 用 media_file_repository.upsert 写入 /media/tv/Show/Season 01/01.mkv（size=5, mtime=1000, season 1, ep 1）
    return library, source, mirror, series_id, media_file_id
```

测试：

```python
def test_generate_strm_plan_for_matched_openlist_library(admin_client, tmp_path) -> None:
    library, source, mirror, series_id, media_file_id = seed_openlist_library(admin_client, tmp_path)
    admin_client.patch(f"/api/v1/sources/{source['id']}", json={
        "strm_base_url": "http://nas:5244",
    })
    admin_client.put(f"/api/v1/libraries/{library['id']}/strm", json={
        "mode": "local_mirror", "endpoint_id": mirror["id"],
        "root_path": str(tmp_path / "mirror/tv"),
    })
    task = admin_client.post(f"/api/v1/libraries/{library['id']}/strm-plans", json={}).json()["data"]
    finished = wait_for_task(admin_client, task["id"])
    assert finished["data"]["status"] == "succeeded"
    plan = admin_client.get(f"/api/v1/plans/{finished['data']['result']['plan_id']}").json()["data"]
    assert plan["kind"] == "strm"
    assert plan["mode"] == "local_mirror"
    item = plan["items"][0]
    assert item["action"] == "strm"
    change = item["sidecars"]["strm"]["changes"][0]
    assert change["kind"] == "strm"
    assert change["change"] == "create"
    assert change["dst"].endswith("Show/Season 01/01.strm")
    assert change["content"] == "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
```

再补：
- 未配置镜像 → 400/409。
- 电影库 → 400。
- 无变更（先执行一次，再生成）→ task `failed`，错误信息含“没有需要变更”。
- `cleanup-plans` 生成全删除项。
- 只读源库仍可生成。

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/api/test_strm_plans.py -v`
Expected: FAIL，路由/服务不存在。

- [ ] **Step 3: 实现 `StrmPlanService.build`**

流程：
1. `libraries.get(library_id)`；不存在 `NotFound`。
2. 校验 `media_type in {"tv","anime"}`、源端点 `type == "openlist"`、`resolve_strm_mirror_config(library.strm)` 非空；否则 `ValidationError`。
3. 取目标端点；`storage_factory.for_source(destination)`。
4. 载入 `series.list_by_library`、`media_files.list_by_library`（可选 `series_ids` 过滤）；为有可执行文件的剧集载入 seasons/episodes。
5. `expected = expected_artifacts(...)`；`cleanup=True` 时 `expected = []`。`representative_media_file_by_series` 从该剧集全部媒体文件（含 `missing`）中取最小 id；`active_series_ids` / `eligible_series_ids` 分别由 `index_state == "active"` 与匹配状态构造。
6. 读实际文件：`storage.list_files(config.root_path)`；若根不存在（`storage.exists` 为假）按空处理；按 `path_key(path)` 建 `actual`。
7. `registered = artifacts.list_by_library(library_id, states=["active"])`。
8. `changes = plan_changes(..., force_delete=cleanup)`。
9. 按 `media_file_id` 分组；每组 `NewPlanItem(media_file_id, action="strm", src_path=primary_src, dst_path=primary_dst, sidecars={"strm": {"url": url, "changes": [...]}}, expected_size_bytes=None, expected_mtime_ms=None)`。
10. 无 changes → `ValidationError("镜像已是最新，没有需要变更的条目")`。
11. summary：
```python
{
  "items": len(items),
  "strm_create": count("create"),
  "strm_update": count("update"),
  "strm_delete": count("delete"),
  "conflicts": count("conflict"),
  "artifacts": total_changes,
  "strm": compact_strm_mirror_config(config),
}
```
12. `plans.create(kind="strm", mode=config.mode, undo_of_plan_id=None, summary=summary, items=items, now_ms=clock())`。

`change` 字典字段：`kind, change, dst, content, previous_content, previous_sha256, source_url, previous_size_bytes, previous_mtime_ms, reason, status="pending"`。`content` 在 create/update 是期望内容、在 delete 是登记内容（供撤销重建）；`previous_*` 只在 update/delete 出现。

- [ ] **Step 4: 实现 TaskService / runner / API**

`TaskService` 构造增加 `sources: SourceEndpointRepository`：
```python
def enqueue_strm_plan(self, library_id: int, series_ids: list[int] | None = None) -> Task:
    # libraries.get -> NotFound；media_type in {"tv","anime"}；sources.get(library.endpoint_id).type == "openlist"；
    # library.strm 非空；否则 ValidationError
    return self._tasks.create(type="plan", library_id=library_id, plan_id=None,
                              params={"mode": "strm", "series_ids": series_ids}, now_ms=self._clock())
def enqueue_strm_cleanup(self, library_id: int) -> Task:
    # 同样的库/源/配置校验
    return self._tasks.create(type="plan", library_id=library_id, plan_id=None,
                              params={"mode": "strm", "cleanup": True}, now_ms=self._clock())
```
`series_ids=None` 时不写入 params 键。

`runner._run_plan`：
```python
mode = task.params.get("mode")
if mode == "strm":
    plan = self._strm_plan_service.build(
        task.library_id,
        progress=lambda done, total: self._task_progress(task, done, total, f"生成镜像计划中 {done}/{total}"),
        series_ids=series_ids,
        cleanup=bool(task.params.get("cleanup", False)),
    )
else:
    plan = self._plan_service.build(...)
```
`TaskRunner.__init__` 增加 `strm_plan_service`；`main.py` 构造 `StrmArtifactRepository`、`StrmPlanService` 并传入，同时给 `TaskService` 传入 `source_repository`。

API 路由与 `StrmPlanCreateRequest{series_ids: list[int] | None}`；两个 POST 都返回 `ApiResponse[TaskOut]`。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd backend && uv run pytest tests/api/test_strm_plans.py tests/api/test_plans.py -v`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add backend/app/application/strm_plan_service.py backend/app/application/task_service.py \
  backend/app/workers/runner.py backend/app/main.py \
  backend/app/api/schemas/libraries.py backend/app/api/v1/libraries.py \
  backend/tests/api/test_strm_plans.py
git commit -m "feat: generate strm mirror plans"
```

---

## Task 9: 执行 STRM 计划

**Files:**
- Create: `backend/app/application/file_writers.py`
- Create: `backend/app/application/strm_execute_service.py`
- Modify: `backend/app/application/execute_service.py`（改用共享上传助手）
- Modify: `backend/app/application/task_service.py`（execute/retry 允许 `kind='strm'`）
- Modify: `backend/app/workers/runner.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/api/test_strm_execute.py`
- Test: `backend/tests/api/test_strm_execute_openlist.py`

**Interfaces:**
- Consumes: `Plan`、`operations`、`strm_artifacts`、`StorageFactory`、`ImageFetcher`。
- Produces:
  - `upload_bytes(storage, dst, content: bytes, *, overwrite=False) -> None`
  - `upload_image_file(image_fetcher, storage, url, dst, *, overwrite=False) -> None`
  - `StrmExecuteService.execute(plan_id, progress=None, should_cancel=None, only_failed=False) -> ExecutionSummary`
  - `TaskService.enqueue_execute` / `enqueue_retry_failed` 允许 `kind == "strm"`

- [ ] **Step 1: 写失败的执行测试**

```python
def create_strm_plan(client, library_id, source_id, mirror_id, tmp_path) -> int:
    client.patch(f"/api/v1/sources/{source_id}", json={"strm_base_url": "http://nas:5244"})
    client.put(f"/api/v1/libraries/{library_id}/strm", json={
        "mode": "local_mirror", "endpoint_id": mirror_id,
        "root_path": str(tmp_path / "mirror/tv"),
    })
    task = client.post(f"/api/v1/libraries/{library_id}/strm-plans", json={}).json()["data"]
    finished = wait_for_task(client, task["id"])
    return finished["data"]["result"]["plan_id"]

def test_execute_writes_strm_and_optional_artifacts(admin_client, tmp_path) -> None:
    library, source, mirror, series_id, media_file_id = seed_openlist_library(admin_client, tmp_path)
    plan_id = create_strm_plan(admin_client, library["id"], source["id"], mirror["id"], tmp_path)
    admin_client.post(f"/api/v1/plans/{plan_id}/confirm")
    task = admin_client.post(f"/api/v1/plans/{plan_id}/execute").json()["data"]
    assert wait_for_task(admin_client, task["id"])["data"]["status"] == "succeeded"
    strm = tmp_path / "mirror/tv/Show/Season 01/01.strm"
    assert strm.read_text(encoding="utf-8") == "http://nas:5244/d/media/tv/Show/Season%2001/01.mkv\n"
    assert strm.with_suffix(".nfo").exists()
    assert (tmp_path / "mirror/tv/Show/poster.jpg").exists()
    plan = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert plan["status"] == "completed"
    assert plan["items"][0]["status"] == "succeeded"
```

测试里把 `client.app.state.strm_execute_service._image_fetcher` 换成写临时 JPEG 的 fake（参考 `tests/api/test_plan_series_sidecars.py`），避免访问网络。

再补：
- 目标已有用户 `.strm` → item `skipped`，用户文件字节不变。
- 登记文件被外部修改 → 第二次计划 `conflict`，执行跳过，内容不变。
- 源库只读（`source.writable=false`）→ 执行成功。
- 只读目标端点 → task `failed`，错误含“只读”。
- 关闭 poster 后重新生成并执行 → `poster.jpg` 删除。
- 源媒体文件标记 `missing` 后生成并执行 → `.strm` 与 NFO 删除，空目录清理。
- 取消：`execute(plan_id, should_cancel=lambda: True)` → `canceled`。
- OpenList 目标：`@respx.mock` 模拟 `fs/get`、`fs/mkdir`、`fs/put`、`fs/rename`、`fs/remove`；断言 `File-Path` 头与 `Authorization`。

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/api/test_strm_execute.py -v`
Expected: FAIL，服务不存在。

- [ ] **Step 3: 实现共享上传助手并改造 ExecuteService**

`file_writers.py`：
```python
def upload_bytes(storage: StorageBackend, dst: str, content: bytes, *, overwrite: bool = False) -> None:
    # mkstemp -> write/flush/fsync -> storage.upload(temp, dst, overwrite=overwrite) -> unlink
def upload_image_file(image_fetcher: ImageFetcher, storage: StorageBackend, url: str, dst: str, *, overwrite: bool = False) -> None:
    # temp = image_fetcher.fetch(url); storage.upload(...); unlink
```
`ExecuteService._upload_bytes` / `_upload_image` 改为调用这两个助手；现有测试必须保持通过。

- [ ] **Step 4: 实现 `StrmExecuteService.execute`**

流程：
1. `plans.get`；`kind != "strm"` → `ValidationError`。
2. 从 `plan.summary["strm"]` 读取 `endpoint_id`、`root_path`；取目标端点，要求 `writable and capabilities.can_write`，否则 `PermissionDenied`；`storage_factory.for_source(destination)`。
3. `workers = effective_execution_workers(library.execution_concurrency, destination.type)`。
4. `transition_status(["confirmed","partial","failed"], "executing")`。
5. 按 item 并行（`ThreadPoolExecutor`）；每个 item 的 `sidecars["strm"]["changes"]` 顺序处理：
   - `conflict`：跳过并记录原因。
   - `create`：`_ensure_dirs`；文本用 `change["content"]` 调 `upload_bytes(overwrite=False)`；图片用 `change["source_url"]` 调 `upload_image_file(overwrite=False)`；`FileExistsError` → 冲突跳过；成功后 `artifacts.upsert(state="active")`；记录 `upload` 操作（`created_object=True`）。
   - `update`：先用 `storage.stat` 校验 size/mtime 与 `previous_size_bytes`/`previous_mtime_ms` 一致，不一致 → 冲突跳过；`upload_bytes(change["content"], overwrite=True)`；`artifacts.update_content(...)`；记录 `upload` 操作（`created_object=False`）。
   - `delete`：`stat` 校验 size/mtime 与 `previous_size_bytes`/`previous_mtime_ms` 一致；`storage.delete(dst)`；`artifacts.set_state("deleted")`；记录 `delete` 操作（`created_object=False`）。文件不存在视为已完成。
   - 每个 change 处理完后把 `status` 写回 sidecar，并调用 `plans.update_item_sidecars`。
6. 删除类操作完成后，从 `root_path` 向上清理空目录（不删除镜像根）；记录 `rmdir` 操作。
7. item 状态：主 `strm` change 成功 → `succeeded`（可选产物失败写入 `error_message`）；主 change 失败 → `failed`；全部冲突 → `skipped`。
8. 计划最终状态：无失败且无可选产物失败 → `completed`；有成功也有失败/可选失败 → `partial`；全失败 → `failed`；取消 → `canceled`。
9. 进度回调与 SSE 复用 `_plan_progress`；`only_failed=True` 时只处理状态为 `failed` / `pending` 的条目，与现有执行一致。

- [ ] **Step 5: 接入 TaskService / runner**

`enqueue_execute` / `enqueue_retry_failed` 的 kind 检查改为 `plan.kind in {"apply","strm"}`。
`runner._run_execute`：
```python
plan = self._plans.get(plan_id)  # TaskRunner needs PlanRepository, or pass kind via task
if plan is not None and plan.kind == "strm":
    summary = self._strm_execute_service.execute(plan_id, progress=..., should_cancel=..., only_failed=...)
else:
    summary = self._execute_service.execute(...)
```
`TaskRunner.__init__` 增加 `strm_execute_service` 与 `plans`；`main.py` 构造并传入。

- [ ] **Step 6: 运行测试确认通过**

Run: `cd backend && uv run pytest tests/api/test_strm_execute.py tests/api/test_strm_execute_openlist.py tests/api/test_plans.py tests/api/test_execute_same_file.py -v`
Expected: PASS。

- [ ] **Step 7: 提交**

```bash
git add backend/app/application/file_writers.py backend/app/application/strm_execute_service.py \
  backend/app/application/execute_service.py backend/app/application/task_service.py \
  backend/app/workers/runner.py backend/app/main.py \
  backend/tests/api/test_strm_execute.py backend/tests/api/test_strm_execute_openlist.py
git commit -m "feat: execute strm mirror plans"
```

---

## Task 10: 撤销 STRM 计划

**Files:**
- Create: `backend/app/application/strm_undo_service.py`
- Modify: `backend/app/application/task_service.py`（undo 允许 `kind='strm'`）
- Modify: `backend/app/workers/runner.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/api/test_strm_undo.py`

**Interfaces:**
- Consumes: 原计划 `sidecars["strm"]["changes"]`（含执行后写回的 `status`）、`operations`、`strm_artifacts`。
- Produces:
  - `StrmUndoService(plans, operations, sources, libraries, artifacts, storage_factory, image_fetcher=None, clock=now_ms)`
  - `StrmUndoService.undo(plan_id, progress=None, should_cancel=None) -> ExecutionSummary`
  - `TaskService.enqueue_undo` 允许 `kind == "strm"`

- [ ] **Step 1: 写失败的撤销测试**

```python
from tests.api.test_strm_execute import create_strm_plan

def setup_executed_strm_plan(client, tmp_path) -> int:
    library, source, mirror, _, _ = seed_openlist_library(client, tmp_path)
    plan_id = create_strm_plan(client, library["id"], source["id"], mirror["id"], tmp_path)
    client.post(f"/api/v1/plans/{plan_id}/confirm")
    task = client.post(f"/api/v1/plans/{plan_id}/execute").json()["data"]
    wait_for_task(client, task["id"])
    return plan_id

def test_undo_restores_previous_strm_and_recreates_deleted_files(admin_client, tmp_path) -> None:
    plan_id = setup_executed_strm_plan(admin_client, tmp_path)
    task = admin_client.post(f"/api/v1/plans/{plan_id}/undo").json()["data"]
    assert wait_for_task(admin_client, task["id"])["data"]["status"] == "succeeded"
    assert not (tmp_path / "mirror/tv/Show/Season 01/01.strm").exists()
    assert admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]["status"] == "undone"
```

再补：
- 更新后撤销：先改 `strm_base_url` 生成并执行更新，再撤销 → 内容恢复旧 URL。
- 删除后撤销：源 `missing` 执行删除，再撤销 → `.strm` 与 NFO 重建。
- 外部修改后撤销：登记文件大小/时间漂移 → 该条 `skipped`，文件不变，原计划 `partially_undone`。
- 撤销计划本身 kind='undo'、`undo_of_plan_id` 正确。

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/api/test_strm_undo.py -v`
Expected: FAIL，服务不存在。

- [ ] **Step 3: 实现 `StrmUndoService.undo`**

1. 原计划 `kind == "strm"`，状态 `completed`/`partial`；从 `summary["strm"]` 取目标端点与镜像根。
2. 收集每个 item 的 changes，仅取 `status == "succeeded"` 的项；无 → `Conflict("没有可撤销的条目")`。
3. 创建撤销计划：`kind="undo"`、`mode=原 mode`、`undo_of_plan_id=原 id`、`summary={"items": n, "strm": 原 summary["strm"]}`、items `NewPlanItem(media_file_id, action="undo", src_path=原 dst, dst_path=原 dst, sidecars={"strm": {"changes": reversed}}, ...)`。
4. 原计划 `["completed","partial"] -> "undoing"`；撤销计划 `executing`。
5. 顺序处理每个 item（撤销串行）：
   - 原 `create` → 校验当前文件 size/mtime 与登记一致；删除；`artifacts.set_state("deleted")`；记录 `delete`。
   - 原 `update` → 校验后 `upload_bytes(previous_content, overwrite=True)`；`artifacts.update_content` 恢复旧哈希/内容；记录 `upload`。
   - 原 `delete` → 先确保父目录存在（记录 `mkdir`）；文本用 `content`，图片用 `source_url` 重新下载；上传；`artifacts.upsert(state="active")`；记录 `upload`。
   - 外部修改 → `skipped` + 原因。
6. 撤销计划 `completed`/`partial`/`failed`；原计划 `undone`/`partially_undone`；失败时原状态恢复。

- [ ] **Step 4: 接入 TaskService / runner**

`enqueue_undo` 的 kind 检查改为 `plan.kind in {"apply","strm"}`。
`runner._run_undo` 通过 `plan.kind` 分派到 `StrmUndoService` 或现有 `UndoService`。
`main.py` 构造 `StrmUndoService`（传入共享 `image_fetcher`）并传入 `TaskRunner`。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd backend && uv run pytest tests/api/test_strm_undo.py tests/api/test_plans.py -v`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add backend/app/application/strm_undo_service.py backend/app/application/task_service.py \
  backend/app/workers/runner.py backend/app/main.py backend/tests/api/test_strm_undo.py
git commit -m "feat: undo strm mirror plans"
```

---

## Task 11: 计划枚举、OpenAPI 与前端类型

**Files:**
- Modify: `backend/app/api/schemas/enums.py`
- Modify: `backend/app/api/schemas/plans.py`
- Modify: `backend/app/application/plan_service.py`（confirm 允许 strm）
- Test: `backend/tests/api/test_openapi.py`
- Regenerate: `frontend/src/api/schema.d.ts`

**Interfaces:**
- Produces:
  - `PlanKind = Literal["apply","undo","strm"]`
  - `PlanMode = Literal["rename_in_place","archive","local_mirror","openlist_mirror"]`
  - `PlanAction = Literal["rename","archive","undo","strm"]`
  - `PlanCreateMode = Literal["rename_in_place","archive"]`（仅用于创建请求）
  - `PlanSummary` 增加可选 `strm_create`、`strm_update`、`strm_delete`、`conflicts`、`artifacts`

- [ ] **Step 1: 写失败的 OpenAPI 测试**

```python
def test_openapi_exposes_strm_plan_enums(client) -> None:
    schema = client.get("/openapi.json").json()
    plan_mode = schema["components"]["schemas"]["PlanMode"]
    assert "local_mirror" in plan_mode["enum"]
    assert "openlist_mirror" in plan_mode["enum"]
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && uv run pytest tests/api/test_openapi.py -v`
Expected: FAIL。

- [ ] **Step 3: 修改枚举与 schema**

- `enums.py` 按上面的 Literal 定义。
- `PlanCreateRequest.mode` 改用 `PlanCreateMode`。
- `PlanOut.mode` / `PlanSummaryOut.mode` 使用 `PlanMode`。
- `PlanItemOut.action` 使用 `PlanAction`。
- `PlanSummary` 增加可选 `strm_create: int | None` 等字段。
- `PlanService.confirm` 的 kind 检查改为 `kind not in {"apply","strm"}`。

- [ ] **Step 4: 重新生成前端类型**

Run: `cd frontend && pnpm openapi:types`（或 `pnpm check:openapi` 对应的生成脚本）
Expected: `src/api/schema.d.ts` 包含新枚举值。

- [ ] **Step 5: 运行测试**

Run: `cd backend && uv run pytest tests/api/test_openapi.py tests/api/test_plans.py -v`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add backend/app/api/schemas/enums.py backend/app/api/schemas/plans.py \
  backend/app/application/plan_service.py backend/tests/api/test_openapi.py \
  frontend/src/api/schema.d.ts
git commit -m "feat: expose strm plan enums in openapi"
```

---

## Task 12: 前端数据层与源端点表单

**Files:**
- Modify: `frontend/src/domain/source.ts`
- Modify: `frontend/src/domain/library.ts`
- Modify: `frontend/src/domain/plan.ts`
- Modify: `frontend/src/domain/task.ts`
- Modify: `frontend/src/api/sources.ts`
- Modify: `frontend/src/api/libraries.ts`
- Modify: `frontend/src/components/sources/SourceFormDrawer.vue`
- Modify: `frontend/src/i18n/zh-CN.json`
- Test: `frontend/tests/unit/domain-plan.spec.ts`
- Test: `frontend/tests/unit/api-sources.spec.ts`
- Test: `frontend/tests/unit/api-libraries.spec.ts`
- Test: `frontend/tests/component/source-form-drawer.spec.ts`

**Interfaces:**
- Produces:
  - `librarySchema.strm: LibraryStrmConfig | null`（含 `artifact_count`）
  - `planKindSchema` 增加 `"strm"`；`planModeSchema` 增加两种镜像模式；`planActionSchema` 增加 `"strm"`
  - `taskParamsSchema.mode` 增加 `"strm"`
  - `sourceSchema` / `sourceFormBaseSchema` 增加 `strm_base_url`、`strm_url_template`
  - `getStrmConfig(libraryId): Promise<LibraryStrmConfig | null>`
  - `updateStrmConfig(libraryId, config, keepOldArtifacts?): Promise<Library>`
  - `deleteStrmConfig(libraryId, keepOldArtifacts?): Promise<Library>`
  - `deleteLibrary(id, options?: { keepOldArtifacts?: boolean }): Promise<void>`
  - `createStrmPlan(libraryId, seriesIds?): Promise<Task>`
  - `createStrmCleanupPlan(libraryId): Promise<Task>`
  - `testStrmUrl(sourceId, path): Promise<StrmUrlTest>`

- [ ] **Step 1: 写失败的 domain/API 测试**

```ts
it("parses strm plan values", () => {
  expect(planKindSchema.parse("strm")).toBe("strm");
  expect(planModeSchema.parse("local_mirror")).toBe("local_mirror");
  expect(planActionSchema.parse("strm")).toBe("strm");
});

it("posts strm config with keep_old_artifacts", async () => {
  // stub fetch, call updateStrmConfig(3, config, true)
  // assert pathname /api/v1/libraries/3/strm, method PUT,
  // body.config.mode === "local_mirror" && body.keep_old_artifacts === true
});
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && pnpm test tests/unit/domain-plan.spec.ts tests/unit/api-libraries.spec.ts -v`
Expected: FAIL。

- [ ] **Step 3: 修改 zod schema 与 API 客户端**

- `domain/library.ts`：`strmWriteOptionsSchema`、`libraryStrmConfigSchema`；`librarySchema` 增加 `strm: libraryStrmConfigSchema.nullish()`。
- `domain/plan.ts`：扩展枚举；`planItemSidecarsSchema` 增加 `strm` 可选对象（`{url?: string|null, changes: StrmChange[]}`），并保持未知字段容忍。
- `domain/task.ts`：`mode` 枚举加 `"strm"`。
- `domain/source.ts`：schema 与 form base 加两个字段；`toSourcePayload` 对 OpenList 包含非空值。
- `api/libraries.ts`：五个新函数，均用 `request(...)` + `parseResponse`。
- `api/sources.ts`：`testStrmUrl`。

- [ ] **Step 4: 扩展 `SourceFormDrawer.vue`**

OpenList 模式下增加：
- `source-strm-base-url`（`AppInput` mono，占位 `https://media.example.com`，留空回退 `base_url`）
- `source-strm-url-template`（`AppInput` mono，占位 `{base}/d/{path}`）
- `source-strm-test-path`（`AppInput` mono）
- 「测试直链」按钮，调用 `testStrmUrl`，显示 `reachable` / HTTP 状态 / 错误。
表单校验：`strm_base_url` 若填写必须 http(s)；`strm_url_template` 若填写必须包含 `{path}`。保存时并入 `SourceUpdate`/`SourceCreate`。

- [ ] **Step 5: 增加 i18n key**

`source.strm.*`：`sectionTitle`、`baseUrl`、`baseUrlHint`、`urlTemplate`、`urlTemplateHint`、`testPath`、`test`、`reachable`、`unreachable`、`invalidBaseUrl`、`invalidTemplate`。

- [ ] **Step 6: 运行测试**

Run: `cd frontend && pnpm test tests/unit/domain-plan.spec.ts tests/unit/api-sources.spec.ts tests/unit/api-libraries.spec.ts tests/component/source-form-drawer.spec.ts`
Expected: PASS。

- [ ] **Step 7: 提交**

```bash
git add frontend/src/domain frontend/src/api frontend/src/components/sources/SourceFormDrawer.vue \
  frontend/src/i18n/zh-CN.json frontend/tests/unit frontend/tests/component/source-form-drawer.spec.ts
git commit -m "feat(frontend): add strm data layer and source url form"
```

---

## Task 13: 前端媒体库设置、生成入口与计划渲染

**Files:**
- Modify: `frontend/src/components/libraries/LibrarySettingsDrawer.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`
- Modify: `frontend/src/components/plans/PlanLedger.vue`
- Modify: `frontend/src/components/plans/LedgerRow.vue`
- Modify: `frontend/src/components/plans/SidecarChips.vue`
- Modify: `frontend/src/components/plans/PlanSummaryBar.vue`
- Modify: `frontend/src/components/plans/PlanActionBar.vue`
- Modify: `frontend/src/pages/PlansPage.vue`
- Modify: `frontend/src/pages/PlanDetailPage.vue`
- Modify: `frontend/src/lib/labels.ts`
- Modify: `frontend/src/lib/plan.ts`
- Modify: `frontend/src/i18n/zh-CN.json`
- Test: `frontend/tests/component/library-settings-drawer.spec.ts`
- Test: `frontend/tests/component/library-detail-page.spec.ts`
- Test: `frontend/tests/component/plan-ledger.spec.ts`
- Test: `frontend/tests/component/plan-summary-bar.spec.ts`
- Test: `frontend/tests/unit/domain-plan.spec.ts`

**Interfaces:**
- Consumes: Task 12 data layer。
- Produces:
  - `LibrarySettingsDrawer` 新 prop `sources: Source[]`；STRM 分区与保存。
  - `LibraryDetailPage` 的「生成 STRM 计划」「清理镜像」入口。
  - 计划页/详情支持 `kind='strm'`、`mode='local_mirror'|'openlist_mirror'`、`action='strm'`。

- [ ] **Step 1: 写失败的组件测试**

```ts
it("saves strm mirror settings", async () => {
  const wrapper = mountSettings({ library: libraryWithStrm, sources });
  await wrapper.get('[data-testid="settings-strm-mode-openlist"]').trigger("click");
  await wrapper.get('[data-testid="settings-strm-endpoint"]').setValue("2");
  await wrapper.get('[data-testid="settings-strm-root"]').setValue("/strm/tv");
  await wrapper.get('[data-testid="settings-save"]').trigger("click");
  expect(mockedLibraries.updateStrmConfig).toHaveBeenCalledWith(
    3,
    expect.objectContaining({ mode: "openlist_mirror", endpoint_id: 2, root_path: "/strm/tv" }),
    false,
  );
});
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && pnpm test tests/component/library-settings-drawer.spec.ts -v`
Expected: FAIL。

- [ ] **Step 3: 实现 `LibrarySettingsDrawer` STRM 分区**

- 新增 prop `sources: Source[]`；`LibraryDetailPage` 传入 `:sources="sources"`。
- 本地状态：`strmMode: "none" | "local_mirror" | "openlist_mirror"`、`strmEndpointId`、`strmRootPath`、五个开关、`keepOldArtifacts`。
- `reset()` 从 `props.library.strm` 读取；`artifact_count > 0` 时显示提示。
- 校验：模式非 `none` 时端点必填、根路径以 `/` 开头；端点类型必须匹配模式；库媒体类型不是 `tv/anime` 或源不是 OpenList 时禁用并说明。
- `save()`：先计算现有字段 diff，调用 `updateLibrary`；再比较 STRM 配置，调用 `updateStrmConfig` 或 `deleteStrmConfig`；成功后 emit `saved`（使用最后一次返回的 `Library`）。
- test ids：`settings-strm-mode-none/local/openlist`、`settings-strm-endpoint`、`settings-strm-root`、`settings-strm-nfo/poster/fanart/season-poster/thumb`、`settings-strm-keep-old`。

- [ ] **Step 4: 实现生成/清理入口**

`LibraryDetailPage`：
- 头部与 plans tab 增加「生成 STRM 计划」按钮，`data-testid="library-generate-strm-plan"`；仅当 `library.strm` 存在且 `library.media_type !== "movie"` 时启用。
- 点击直接调用 `createStrmPlan(library.id)`，`usePlanGeneration.start(task.id)`；失败 toast。
- STRM 设置分区增加「清理镜像」按钮，二次确认后调用 `createStrmCleanupPlan(library.id)`，同样进入计划生成流程。
- 删除媒体库确认框在 `library.strm?.artifact_count > 0` 时显示「保留旧文件并解除登记」复选框；勾选后 `deleteLibrary(id, {keepOldArtifacts: true})` 带 query 参数。

- [ ] **Step 5: 实现计划渲染**

- `domain/plan.ts`：`planSummarySchema` 增加 `strm_create/strm_update/strm_delete/conflicts/artifacts`。
- `lib/plan.ts`：`planActionAvailability` 允许 `kind === "strm"`；`planItemCounts` 不变；`planKpi` 增加 STRM 计数。
- `PlanLedger.vue`：`PLAN_ACTIONS` 增加 `"strm"`。
- `LedgerRow.vue` / `SidecarChips.vue`：识别 `item.sidecars.strm`，显示直链、变更类型（新建/更新/删除/冲突）与产物数量；冲突显示原因。
- `PlanSummaryBar.vue`：`kind === "strm"` 时显示 total / 新建 / 更新 / 删除 / 冲突。
- `PlanActionBar.vue`：`kind in {"apply","strm"}` 时显示确认/执行/重试/撤销。
- `PlansPage.vue`：`quickAction` 允许 `kind === "strm"`。
- `PlanDetailPage.vue`：标题、模式标签、`activeTaskType` 支持 strm。
- i18n：`plan.kind.strm`、`planMode.local_mirror`、`planMode.openlist_mirror`、`plan.action.strm`、`plan.strm.*`、`plan.kpi.strmCreate/Update/Delete/Conflict`、`library.strm.*`。

- [ ] **Step 6: 运行测试**

Run: `cd frontend && pnpm test tests/component/library-settings-drawer.spec.ts tests/component/library-detail-page.spec.ts tests/component/plan-ledger.spec.ts tests/component/plan-summary-bar.spec.ts tests/unit/domain-plan.spec.ts`
Expected: PASS。

- [ ] **Step 7: 提交**

```bash
git add frontend/src/components/libraries/LibrarySettingsDrawer.vue \
  frontend/src/pages frontend/src/components/plans frontend/src/lib \
  frontend/src/i18n/zh-CN.json frontend/tests
git commit -m "feat(frontend): configure and render strm mirrors"
```

---

## Task 14: 文档与全量验证

**Files:**
- Modify: `backend/README.md`（STRM API 与测试说明）
- Modify: `docs/requirements.md`（可选：新增 STRM 补充说明）
- Modify: `GLOSSARY.md`（已更新，核对无遗漏）

- [ ] **Step 1: 更新文档**

`backend/README.md` 增加：
- `PUT /api/v1/libraries/{id}/strm` 配置示例。
- `POST /api/v1/libraries/{id}/strm-plans` 与 cleanup 说明。
- `POST /api/v1/sources/{id}/strm-test` 说明。
- 提醒：媒体服务器必须能匿名/游客访问 OpenList `/d/` 直链，否则 `.strm` 无法播放。

- [ ] **Step 2: 运行后端全量检查**

Run:
```bash
cd backend && uv run pytest
cd backend && uv run ruff check .
cd backend && uv run mypy app
```
Expected: 全部通过。

- [ ] **Step 3: 运行前端全量检查**

Run:
```bash
cd frontend && pnpm test
cd frontend && pnpm typecheck
cd frontend && pnpm lint
cd frontend && pnpm build
```
Expected: 全部通过。

- [ ] **Step 4: 手动验证最小闭环**

1. 启动后端与前端。
2. 添加 OpenList 源，填写公开基址，用库内文件测试直链。
3. 创建/选择一个 OpenList 源电视剧库并完成扫描、匹配。
4. 配置本地镜像目录，生成 STRM 计划，预览条目与直链。
5. 确认并执行，检查 `.strm`、NFO、海报。
6. 撤销，确认文件恢复。
7. 修改公开基址，重新生成计划，确认 `.strm` 内容更新。
8. 关闭海报开关，生成并执行，确认 `poster.jpg` 被删除。

- [ ] **Step 5: 提交**

```bash
git add backend/README.md docs/requirements.md GLOSSARY.md
git commit -m "docs: document strm mirror generation"
```

---

## Self-Review Notes

- **Spec coverage:** 范围/模式（Task 1、7）、布局（Task 4）、直链（Task 3、6）、写入开关（Task 3、4、9）、计划/对账（Task 5、8）、撤销（Task 10）、API/前端（Task 6、7、11–13）、文档（Task 14）。
- **Review Focus tests:** 用户文件冲突（Task 5、9）；外部修改（Task 5、9、10）；只读源（Task 9）；URL 编码（Task 3）；配置变更/开关关闭/未匹配保留（Task 5、7、9）。
- **Type consistency:** `StrmMirrorConfig`、`StrmWriteOptions`、`StrmArtifactSpec`、`StrmChange`、`StrmArtifact` 在 Task 3–10 使用同一组字段名。
- **Known limitation:** 电影库、撤销计划的重做（redo）、定时同步不在本次范围。
