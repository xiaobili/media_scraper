# 媒体库执行并发与写入开关 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为媒体库增加库级执行并发设置，以及 NFO / 图片写入开关，使计划生成精确反映实际写入内容，并让执行阶段可以按库并行处理计划条目。

**Architecture:** 后端在 `libraries` 表新增 `execution_concurrency` 与 `write_options_json` 两列；写入开关在 `PlanBuilder` 生成计划时固化为产物，NFO 在图片关闭时省略图片引用；执行器用 `ThreadPoolExecutor` 做条目级并行，并在每部剧的全部条目完成后写剧集级产物。前端在现有库设置抽屉中增加“写入与执行”分区，类型由 OpenAPI 生成。

**Tech Stack:** Python 3.14 / FastAPI 0.165 / SQLAlchemy 2 raw SQL / SQLite 3.54 / Alembic；Vue 3.5 + TypeScript 5.9 + zod 4 + Vitest。

**Spec:** `docs/specs/2026-11-27-library-execution-settings.md`

## Global Constraints

- Python `>= 3.14`；后端依赖版本以 `backend/pyproject.toml` 为准，不新增依赖。
- SQLite 表均为 `STRICT`；JSON 列必须是 `TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(...))`；迁移必须保持 `schema.sql` 与迁移链一致。
- `execution_concurrency` 取值 1–16，默认 4；OpenList 执行时实际取 `min(值, 4)`。
- `write_options_json` 空对象 `{}` 表示全部开启；保存时只保留与默认不同的项。
- `PATCH /api/v1/libraries/{id}` 对 `write_options` 整体替换，不深合并；`LibraryOut.write_options` 返回合并默认值后的完整结构。
- 写入开关在生成计划时快照；并发值在执行时读取。
- 撤销保持串行；取消后不再调度新条目，在跑条目完成。
- `execution_concurrency=1` 必须复现当前串行顺序。
- 所有前端文案走 `frontend/src/i18n/zh-CN.json`；不硬编码中文。
- 每个任务结束前必须跑对应测试并提交；提交信息使用 Conventional Commits。

## Review Focus

1. **开关组合**：NFO 开/关与图片总开关、四个子开关交叉时，计划里只出现该出现的产物，且 NFO 不引用未写入的图片。
2. **并发下的取消**：取消后不再调度新条目，在跑条目完成并如实记录，计划状态为 `canceled`，不产生半写文件。
3. **并发下的失败隔离**：单条失败不影响其他条目，计划为 `partial`，剧集级产物每部剧仍只执行一次。
4. **同一剧集目录的并发创建**：多个条目同时归档到同一新目录时，不重复记录 `mkdir`、不因竞态失败。
5. **旧库与旧计划**：迁移后的旧库默认为并发 4、全开；迁移前生成的计划执行行为不变。
6. **并发为 1 的确定性**：条目、剧集级产物的执行顺序与当前串行实现一致。
7. **OpenList 并发**：实际并发不超过 4；`_provider_cache` 在多线程下不重复请求。

---

### Task 1: 写入开关值对象

**Files:**
- Create: `backend/app/domain/values/write_options.py`
- Test: `backend/tests/unit/test_write_options.py`

**Interfaces:**
- Produces:
  - `WriteOptions`（frozen dataclass，字段 `nfo: bool = True`、`images_enabled: bool = True`、`poster: bool = True`、`fanart: bool = True`、`season_poster: bool = True`、`thumb: bool = True`）
  - `DEFAULT_WRITE_OPTIONS: WriteOptions`
  - `resolve_write_options(raw: Mapping[str, object] | None) -> WriteOptions`
  - `compact_write_options(options: WriteOptions) -> dict[str, object]`
  - `write_options_payload(options: WriteOptions) -> dict[str, object]`

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_write_options.py -v`
Expected: FAIL with `ModuleNotFoundError: app.domain.values.write_options`

- [ ] **Step 3: Implement the value object**

Create `backend/app/domain/values/write_options.py` with the dataclass and three functions. Rules:
- `resolve_write_options` only accepts real `bool` values; ignore unknown keys and non-bool values.
- Nested `images` must be a mapping; missing sub-keys default to `True`.
- `compact_write_options` omits keys equal to defaults; omit `images` entirely when `images_enabled` and all four sub-switches are `True`; when `images_enabled` is `False`, keep sub-switch values that differ from `True` so turning images back on restores them.
- `write_options_payload` always returns the full nested structure.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_write_options.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/app/domain/values/write_options.py backend/tests/unit/test_write_options.py
git commit -m "feat(domain): add library write options value object"
```

---

### Task 2: 媒体库持久化与迁移

**Files:**
- Modify: `backend/app/domain/models/library.py`
- Modify: `backend/app/adapters/db/repositories/libraries.py`
- Create: `backend/migrations/versions/0004_library_execution_settings.py`
- Modify: `backend/app/adapters/db/schema.sql`
- Modify: `docs/db/schema.sql`
- Test: `backend/tests/integration/test_migrations.py`

**Interfaces:**
- Consumes: `WriteOptions` not required here.
- Produces:
  - `Library.execution_concurrency: int = 4`
  - `Library.write_options: dict[str, object] = {}`
  - `LibraryRepository.create(..., execution_concurrency: int = 4, write_options: dict[str, object] | None = None)`
  - `LibraryRepository.update(..., execution_concurrency: int | None = None, write_options: dict[str, object] | None = None)`

- [ ] **Step 1: Add the failing migration test**

Append to `backend/tests/integration/test_migrations.py`:

```python
def test_0004_adds_library_execution_settings_with_defaults(tmp_path: Path) -> None:
    database = tmp_path / "migrated.db"
    config = alembic_config(database)
    command.upgrade(config, "0003_plan_series_sidecars")
    seed_legacy_plan(database)
    command.upgrade(config, "head")

    connection = sqlite3.connect(database)
    try:
        row = connection.execute(
            "SELECT execution_concurrency, write_options_json "
            "FROM libraries WHERE id = 1"
        ).fetchone()
    finally:
        connection.close()

    assert row == (4, "{}")
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && uv run pytest tests/integration/test_migrations.py::test_0004_adds_library_execution_settings_with_defaults -v`
Expected: FAIL with `sqlite3.OperationalError: no such column: execution_concurrency`

- [ ] **Step 3: Add the domain fields**

In `backend/app/domain/models/library.py`, import `field` from `dataclasses` and append two fields at the end of `Library` (dataclass fields with defaults must come last):

```python
    execution_concurrency: int = 4
    write_options: dict[str, object] = field(default_factory=dict)
```

- [ ] **Step 4: Add the migration**

Create `backend/migrations/versions/0004_library_execution_settings.py`:

```python
"""library execution settings

Revision ID: 0004_library_execution_settings
Revises: 0003_plan_series_sidecars
Create Date: 2026-11-27 00:00:00.000000
"""

from __future__ import annotations

from alembic import op

revision = "0004_library_execution_settings"
down_revision = "0003_plan_series_sidecars"
branch_labels = None
depends_on = None

_UPGRADE = (
    "ALTER TABLE libraries ADD COLUMN execution_concurrency INTEGER NOT NULL "
    "DEFAULT 4 CHECK (execution_concurrency BETWEEN 1 AND 16)",
    "ALTER TABLE libraries ADD COLUMN write_options_json TEXT NOT NULL "
    "DEFAULT '{}' CHECK (json_valid(write_options_json))",
)

_DOWNGRADE = (
    "ALTER TABLE libraries DROP COLUMN write_options_json",
    "ALTER TABLE libraries DROP COLUMN execution_concurrency",
)


def upgrade() -> None:
    for statement in _UPGRADE:
        op.get_bind().exec_driver_sql(statement)


def downgrade() -> None:
    for statement in _DOWNGRADE:
        op.get_bind().exec_driver_sql(statement)
```

- [ ] **Step 5: Update the canonical schema**

In both `backend/app/adapters/db/schema.sql` and `docs/db/schema.sql`, add the two columns inside `CREATE TABLE libraries` immediately after `row_version` and before `UNIQUE (...)`:

```sql
    execution_concurrency  INTEGER NOT NULL DEFAULT 4
                           CHECK (execution_concurrency BETWEEN 1 AND 16),
    write_options_json     TEXT    NOT NULL DEFAULT '{}'
                           CHECK (json_valid(write_options_json)),
```

- [ ] **Step 6: Normalize whitespace in the drift test**

SQLite appends `ALTER TABLE ADD COLUMN` definitions to the stored `CREATE TABLE` text, so column order matches but whitespace does not. In `backend/tests/integration/test_migrations.py`, change `schema_objects` to normalize the SQL text (this keeps the full DDL comparison while ignoring formatting):

```python
def _normalize_sql(sql: str | None) -> str | None:
    return " ".join(sql.split()) if sql else sql


def schema_objects(database: Path) -> list[tuple[str, str, str, str | None]]:
    connection = sqlite3.connect(database)
    try:
        rows = connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' AND name <> 'alembic_version' "
            "ORDER BY type, name"
        ).fetchall()
    finally:
        connection.close()
    return [
        (kind, name, table, _normalize_sql(sql))
        for kind, name, table, sql in rows
    ]
```

- [ ] **Step 7: Update the repository**

In `backend/app/adapters/db/repositories/libraries.py`:
- Add `execution_concurrency` and `write_options_json` to `_SELECT`.
- In `_to_library`, set `execution_concurrency=int(row["execution_concurrency"])` and `write_options=dict(json.loads(row["write_options_json"]))`.
- `create`: add `execution_concurrency: int = 4` and `write_options: dict[str, object] | None = None`, include the columns in `INSERT`, and serialize with `json.dumps(write_options or {}, ensure_ascii=False)`.
- `update`: add `execution_concurrency: int | None = None` and `write_options: dict[str, object] | None = None`; in the `UPDATE` statement use `execution_concurrency = COALESCE(:execution_concurrency, execution_concurrency)` and `write_options_json = COALESCE(:write_options_json, write_options_json)` so an omitted value preserves the stored one. Serialize a provided value with `json.dumps(write_options, ensure_ascii=False)` and pass `None` when omitted.
- Return both columns in `RETURNING`. These defaults keep `LibraryService` call sites working until Task 3 wires the new parameters through.

- [ ] **Step 8: Run migration tests**

Run: `cd backend && uv run pytest tests/integration/test_migrations.py -v`
Expected: PASS, including `test_migration_chain_matches_schema_sql`.

- [ ] **Step 9: Run the affected unit tests**

Run: `cd backend && uv run pytest tests/unit/test_plan_builder.py tests/api/test_libraries.py -v`
Expected: PASS (the new dataclass fields and repository arguments have defaults, so existing constructors and service call sites keep working)

- [ ] **Step 10: Commit**

```bash
git add backend/app/domain/models/library.py \
  backend/app/adapters/db/repositories/libraries.py \
  backend/migrations/versions/0004_library_execution_settings.py \
  backend/app/adapters/db/schema.sql docs/db/schema.sql \
  backend/tests/integration/test_migrations.py
git commit -m "feat(backend): persist library execution settings"
```

---

### Task 3: API 模型与服务接线

**Files:**
- Modify: `backend/app/api/schemas/libraries.py`
- Modify: `backend/app/api/v1/libraries.py`
- Modify: `backend/app/application/library_service.py`
- Modify: `backend/app/adapters/db/repositories/libraries.py` (call sites)
- Test: `backend/tests/api/test_libraries.py`

**Interfaces:**
- Consumes: `resolve_write_options`, `compact_write_options`, `write_options_payload` from Task 1; repository fields from Task 2.
- Produces:
  - `LibraryWriteOptions`（输入，字段全为 `bool | None`，`images: ImageWriteOptions | None`）
  - `WriteOptionsOut`（输出，全部必填）
  - `LibraryOut.execution_concurrency: int`
  - `LibraryOut.write_options: WriteOptionsOut`

- [ ] **Step 1: Add failing API tests**

Append to `backend/tests/api/test_libraries.py`:

```python
def test_library_execution_settings_default_and_resolved(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()

    library = create_library(admin_client, source["id"], root)

    assert library["execution_concurrency"] == 4
    assert library["write_options"] == {
        "nfo": True,
        "images": {
            "enabled": True,
            "poster": True,
            "fanart": True,
            "season_poster": True,
            "thumb": True,
        },
    }


def test_library_update_replaces_write_options(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()
    library = create_library(admin_client, source["id"], root)

    response = admin_client.patch(
        f"/api/v1/libraries/{library['id']}",
        json={
            "execution_concurrency": 8,
            "write_options": {"nfo": False, "images": {"poster": False}},
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["execution_concurrency"] == 8
    assert data["write_options"]["nfo"] is False
    assert data["write_options"]["images"]["poster"] is False
    assert data["write_options"]["images"]["fanart"] is True
    assert data["write_options"]["images"]["enabled"] is True


def test_library_rejects_out_of_range_execution_concurrency(
    admin_client: TestClient, media_root: Path
) -> None:
    source = create_local_source(admin_client, media_root)
    root = media_root / "tv"
    root.mkdir()

    for value in (0, 17):
        response = admin_client.post(
            "/api/v1/libraries",
            json={
                "name": "bad",
                "endpoint_id": source["id"],
                "root_path": str(root),
                "media_type": "tv",
                "execution_concurrency": value,
            },
        )
        assert response.status_code == 422, response.text
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd backend && uv run pytest tests/api/test_libraries.py -v`
Expected: FAIL because the response has no `execution_concurrency` / `write_options`

- [ ] **Step 3: Add the schemas**

In `backend/app/api/schemas/libraries.py`, import `resolve_write_options` / `write_options_payload` and add:

```python
class ImageWriteOptions(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    enabled: bool | None = None
    poster: bool | None = None
    fanart: bool | None = None
    season_poster: bool | None = None
    thumb: bool | None = None


class LibraryWriteOptions(OmitNoneModel):
    model_config = ConfigDict(extra="allow")

    nfo: bool | None = None
    images: ImageWriteOptions | None = None


class ImageWriteOptionsOut(BaseModel):
    enabled: bool
    poster: bool
    fanart: bool
    season_poster: bool
    thumb: bool


class WriteOptionsOut(BaseModel):
    nfo: bool
    images: ImageWriteOptionsOut

    @classmethod
    def from_domain(cls, raw: dict[str, object]) -> "WriteOptionsOut":
        payload = write_options_payload(resolve_write_options(raw))
        return cls.model_validate(payload)
```

Add to `LibraryCreate`:

```python
    execution_concurrency: int = Field(default=4, ge=1, le=16)
    write_options: LibraryWriteOptions = Field(default_factory=LibraryWriteOptions)
```

Add to `LibraryUpdate`:

```python
    execution_concurrency: int | None = Field(default=None, ge=1, le=16)
    write_options: LibraryWriteOptions | None = None
```

Add to `LibraryOut`:

```python
    execution_concurrency: int
    write_options: WriteOptionsOut
```

In `LibraryOut.from_domain`, set:

```python
    execution_concurrency=library.execution_concurrency,
    write_options=WriteOptionsOut.from_domain(library.write_options),
```

- [ ] **Step 4: Strip nested `None` values in the API payload**

In `backend/app/api/v1/libraries.py`, replace the `("exclusions", "templates")` loop with a recursive helper that also handles `write_options`:

```python
def _drop_none(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: _drop_none(item)
            for key, item in value.items()
            if item is not None
        }
    return value


def _library_payload(payload: LibraryCreate | LibraryUpdate) -> dict[str, object]:
    data = payload.model_dump(exclude_unset=isinstance(payload, LibraryUpdate))
    for key in ("exclusions", "templates", "write_options"):
        value = data.get(key)
        if isinstance(value, dict):
            data[key] = _drop_none(value)
    return data
```

- [ ] **Step 5: Wire the service**

In `backend/app/application/library_service.py`, import `compact_write_options` / `resolve_write_options` and extend `create` / `update`.

`create` signature additions:

```python
        execution_concurrency: int = 4,
        write_options: dict[str, object] | None = None,
```

Before calling the repository:

```python
        if not 1 <= execution_concurrency <= 16:
            raise ValidationError("execution_concurrency 必须是 1 到 16 的整数")
        stored_write_options = compact_write_options(
            resolve_write_options(write_options)
        )
```

Pass `execution_concurrency=execution_concurrency` and `write_options=stored_write_options` to `self._libraries.create(...)`.

`update` signature additions:

```python
        execution_concurrency: int | None = None,
        write_options: dict[str, object] | None = None,
```

Before calling the repository:

```python
        new_concurrency = (
            execution_concurrency
            if execution_concurrency is not None
            else existing.execution_concurrency
        )
        if not 1 <= new_concurrency <= 16:
            raise ValidationError("execution_concurrency 必须是 1 到 16 的整数")
        new_write_options = (
            compact_write_options(resolve_write_options(write_options))
            if write_options is not None
            else existing.write_options
        )
```

Pass `execution_concurrency=new_concurrency` and `write_options=new_write_options` to `self._libraries.update(...)`.

- [ ] **Step 6: Run the API tests**

Run: `cd backend && uv run pytest tests/api/test_libraries.py tests/api/test_library_previews.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add backend/app/api/schemas/libraries.py backend/app/api/v1/libraries.py \
  backend/app/application/library_service.py \
  backend/app/adapters/db/repositories/libraries.py \
  backend/tests/api/test_libraries.py
git commit -m "feat(api): expose library execution settings"
```

---

### Task 4: 计划生成遵循写入开关

**Files:**
- Modify: `backend/app/domain/services/plan_builder.py`
- Test: `backend/tests/unit/test_plan_builder.py`

**Interfaces:**
- Consumes: `resolve_write_options` / `WriteOptions` from Task 1; `Library.write_options` from Task 2.
- Produces: no signature change to `build_plan(library, mode, entries)`; sidecar presence changes based on `library.write_options`.

- [ ] **Step 1: Extend the test helper and add failing tests**

In `backend/tests/unit/test_plan_builder.py`, change `make_library` to accept write options:

```python
def make_library(
    root: str = "/media/tv",
    *,
    write_options: dict[str, object] | None = None,
) -> Library:
    return Library(
        # ... existing fields unchanged ...
        write_options=write_options or {},
    )
```

Add tests:

```python
def test_nfo_switch_off_omits_episode_and_series_nfo() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1),
            episode_still_url="https://img/still1.jpg",
            season_poster_url="https://img/season1.jpg",
        )
    ]
    result = build_plan(
        make_library(write_options={"nfo": False}),
        "archive",
        entries,
    )

    assert "episode_nfo" not in result.items[0].sidecars
    assert all(sidecar.kind != "series_nfo" for sidecar in result.series_sidecars)


def test_images_switch_off_omits_all_image_products() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1),
            episode_still_url="https://img/still1.jpg",
            season_poster_url="https://img/season1.jpg",
        )
    ]
    result = build_plan(
        make_library(write_options={"images": {"enabled": False}}),
        "archive",
        entries,
    )

    assert "images" not in result.items[0].sidecars
    assert all(
        sidecar.kind not in {"poster", "fanart", "season_poster"}
        for sidecar in result.series_sidecars
    )


def test_individual_image_switches_omit_only_matching_products() -> None:
    entries = [
        PlanEntry(
            series=make_series(),
            media_file=make_media_file(1),
            episode_still_url="https://img/still1.jpg",
            season_poster_url="https://img/season1.jpg",
        )
    ]
    result = build_plan(
        make_library(write_options={"images": {"poster": False, "thumb": False}}),
        "archive",
        entries,
    )

    assert "images" not in result.items[0].sidecars
    kinds = {sidecar.kind for sidecar in result.series_sidecars}
    assert kinds == {"series_nfo", "fanart", "season_poster"}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_plan_builder.py -v`
Expected: FAIL because sidecars are still generated

- [ ] **Step 3: Implement the conditionals**

In `build_plan`, resolve once before the loop:

```python
    options = resolve_write_options(library.write_options)
```

Apply:
- Only add `sidecars["episode_nfo"]` when `options.nfo`.
- Only add the thumb image when `options.images_enabled and options.thumb`.
- Inside `series_has_series_dir`:
  - Add `series_nfo` only when `options.nfo`.
  - Add `poster` only when `options.images_enabled and options.poster and series.poster_url`.
  - Add `fanart` only when `options.images_enabled and options.fanart and series.fanart_url`.
- Add `season_poster` only when `options.images_enabled and options.season_poster and entry.season_poster_url`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_plan_builder.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/domain/services/plan_builder.py backend/tests/unit/test_plan_builder.py
git commit -m "feat(backend): honor write options when building plans"
```

---

### Task 5: NFO 不引用未写入的图片

**Files:**
- Modify: `backend/app/domain/services/nfo_builder.py`
- Modify: `backend/app/application/execute_service.py`
- Test: `backend/tests/unit/test_nfo_builder.py`
- Test: `backend/tests/api/test_plan_series_sidecars.py`

**Interfaces:**
- Produces: `build_tvshow_nfo(series, seasons, episodes, *, poster: bool = True, fanart: bool = True) -> str`
- Consumes: plan-level sidecars to decide whether poster / fanart will exist.

- [ ] **Step 1: Add the failing unit tests**

Append to `backend/tests/unit/test_nfo_builder.py`:

```python
def test_tvshow_nfo_omits_image_references_when_disabled() -> None:
    text = build_tvshow_nfo(
        make_series(),
        [make_season()],
        [make_episode()],
        poster=False,
        fanart=False,
    )
    root = ET.fromstring(text)

    assert root.find("thumb") is None
    assert root.find("fanart") is None


def test_tvshow_nfo_keeps_enabled_image_references() -> None:
    root = ET.fromstring(
        build_tvshow_nfo(
            make_series(),
            [make_season()],
            [make_episode()],
            poster=True,
            fanart=False,
        )
    )

    assert root.findtext("thumb") == "poster.jpg"
    assert root.find("fanart") is None
```

- [ ] **Step 2: Add the failing end-to-end tests**

Append to `backend/tests/api/test_plan_series_sidecars.py` (it already defines `setup_artwork_library`, `create_confirmed`, and `FakeImageFetcher`; add `import xml.etree.ElementTree as ET` at the top):

```python
def test_write_options_are_snapshotted_into_the_plan(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series_id = setup_artwork_library(admin_client, media_root)
    plan = create_confirmed(admin_client, library["id"])
    admin_client.patch(
        f"/api/v1/libraries/{library['id']}",
        json={"write_options": {"images": {"enabled": False}}},
    )
    fetcher = FakeImageFetcher()
    admin_client.app.state.execute_service._image_fetcher = fetcher

    executed = admin_client.post(f"/api/v1/plans/{plan['id']}/execute")
    task = wait_for_task(admin_client, executed.json()["data"]["id"])

    assert task["status"] == "succeeded"
    folder = media_root / "tv/Show (2008)"
    assert (folder / "poster.jpg").exists()
    assert (folder / "fanart.jpg").exists()
    assert (folder / "season01-poster.jpg").exists()
    assert fetcher.calls


def test_images_disabled_plan_writes_no_images_and_nfo_omits_references(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series_id = setup_artwork_library(admin_client, media_root)
    admin_client.patch(
        f"/api/v1/libraries/{library['id']}",
        json={"write_options": {"images": {"enabled": False}}},
    )
    plan = create_confirmed(admin_client, library["id"])
    fetcher = FakeImageFetcher()
    admin_client.app.state.execute_service._image_fetcher = fetcher

    executed = admin_client.post(f"/api/v1/plans/{plan['id']}/execute")
    task = wait_for_task(admin_client, executed.json()["data"]["id"])

    assert task["status"] == "succeeded"
    folder = media_root / "tv/Show (2008)"
    assert (folder / "tvshow.nfo").exists()
    assert not (folder / "poster.jpg").exists()
    assert not (folder / "fanart.jpg").exists()
    assert not (folder / "season01-poster.jpg").exists()
    assert fetcher.calls == []
    root = ET.fromstring((folder / "tvshow.nfo").read_text(encoding="utf-8"))
    assert root.find("thumb") is None
    assert root.find("fanart") is None
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_nfo_builder.py tests/api/test_plan_series_sidecars.py -v`
Expected: FAIL — `build_tvshow_nfo` rejects `poster` / `fanart`; the API tests still write images when disabled.

- [ ] **Step 4: Implement the keyword-only flags**

In `build_tvshow_nfo`, add `*, poster: bool = True, fanart: bool = True` and guard the two blocks:

```python
    if poster:
        _text(root, "thumb", "poster.jpg")
    if fanart:
        fanart_node = ET.SubElement(root, "fanart")
        _text(fanart_node, "thumb", "fanart.jpg")
```

- [ ] **Step 5: Derive the flags at execution**

In `backend/app/application/execute_service.py`, in `_execute_series_sidecar` where `kind == "series_nfo"`, compute:

```python
                series_ids_with_poster = {
                    series_sidecar.series_id
                    for series_sidecar in plan.series_sidecars
                    if series_sidecar.kind == "poster"
                }
                series_ids_with_fanart = {
                    series_sidecar.series_id
                    for series_sidecar in plan.series_sidecars
                    if series_sidecar.kind == "fanart"
                }
                content = build_tvshow_nfo(
                    series,
                    seasons,
                    episodes,
                    poster=sidecar.series_id in series_ids_with_poster,
                    fanart=sidecar.series_id in series_ids_with_fanart,
                ).encode("utf-8")
```

- [ ] **Step 6: Run the tests**

Run: `cd backend && uv run pytest tests/unit/test_nfo_builder.py tests/api/test_plans.py tests/api/test_plan_series_sidecars.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add backend/app/domain/services/nfo_builder.py \
  backend/app/application/execute_service.py \
  backend/tests/unit/test_nfo_builder.py \
  backend/tests/api/test_plan_series_sidecars.py
git commit -m "feat(backend): omit disabled image references from tvshow nfo"
```

---

### Task 6: 执行并发策略

**Files:**
- Create: `backend/app/domain/services/execution_policy.py`
- Test: `backend/tests/unit/test_execution_policy.py`

**Interfaces:**
- Produces:
  - `MAX_EXECUTION_WORKERS = 16`
  - `MAX_OPENLIST_WORKERS = 4`
  - `effective_execution_workers(concurrency: int, source_type: str) -> int`

- [ ] **Step 1: Write the failing test**

```python
from app.domain.services.execution_policy import effective_execution_workers


def test_local_library_uses_the_configured_value() -> None:
    assert effective_execution_workers(1, "local") == 1
    assert effective_execution_workers(8, "local") == 8


def test_openlist_is_capped_at_four() -> None:
    assert effective_execution_workers(16, "openlist") == 4
    assert effective_execution_workers(2, "openlist") == 2


def test_values_are_clamped_to_the_supported_range() -> None:
    assert effective_execution_workers(0, "local") == 1
    assert effective_execution_workers(99, "local") == 16
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && uv run pytest tests/unit/test_execution_policy.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement the policy**

```python
MAX_EXECUTION_WORKERS = 16
MAX_OPENLIST_WORKERS = 4


def effective_execution_workers(concurrency: int, source_type: str) -> int:
    value = max(1, min(concurrency, MAX_EXECUTION_WORKERS))
    if source_type == "openlist":
        return min(value, MAX_OPENLIST_WORKERS)
    return value
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && uv run pytest tests/unit/test_execution_policy.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/app/domain/services/execution_policy.py backend/tests/unit/test_execution_policy.py
git commit -m "feat(backend): add execution worker policy"
```

---

### Task 7: 执行器条目级并发

**Files:**
- Modify: `backend/app/application/execute_service.py`
- Test: `backend/tests/api/test_execute_concurrency.py`

**Interfaces:**
- Consumes: `effective_execution_workers` from Task 6; `Library.execution_concurrency` from Task 2.
- Produces: `ExecuteService.execute(plan_id, progress=None, should_cancel=None, only_failed=False) -> ExecutionSummary` with unchanged signature; `_execute_item(plan, item, library, storage, series_cache, dir_lock)` and `_ensure_dirs(storage, library, plan, item, target_dir, dir_lock)` gain the lock parameter.

**Implementation shape**

- Load `source` alongside the library/storage: change `_storage_for` to return `(library, source, storage)`; use `source.type` for the worker policy.
- Preload `series_cache` for every `series_id` in `plan.items` and `plan.series_sidecars` before starting the pool.
- Group items by `series_id` in insertion order; group series sidecars by `series_id`.
- Use `ThreadPoolExecutor(max_workers=min(workers, len(plan.items)))`.
- Each item task:
  1. If the shared `cancel_event` is set, return.
  2. If `should_cancel()` is true, set `cancel_event` and a `cancel_requested` flag, then return.
  3. Handle `item.status == "succeeded"` and `only_failed` exactly as the current loop.
  4. Otherwise call `_execute_item(...)` and persist the item status.
  5. Under `state_lock`: increment `succeeded` / `skipped` / `failed`, increment `done`, call `progress(done, total, failed)`.
  6. Decrement the series' remaining counter under `state_lock`; if it reaches zero and the series is not `None` and no cancel is requested, run that series' sidecars inline on this worker.
- Series sidecars for a series run only after all of its items finish; different series can run sidecars in parallel.
- `_ensure_dirs` wraps its loop in `with dir_lock:` so concurrent items never duplicate directory creation.
- If a task raises unexpectedly, store the exception, set `cancel_event`, and after the pool re-raise the stored exception. The existing outer `except Exception` in `execute` performs the single `failed` transition; do not transition to `failed` inside the pool.
- After the pool: if `cancel_requested`, transition to `canceled` and return the summary; otherwise apply the existing `completed` / `partial` / `failed` logic including sidecar failures.
- `execution_concurrency=1` must preserve the current order: items of a series, then that series' sidecars, then the next series.

- [ ] **Step 1: Write the failing concurrency tests**

Create `backend/tests/api/test_execute_concurrency.py` with helpers importing `setup_two_file_library` from `tests.api.test_plan_gaps`, `create_confirmed_plan` from `tests.api.test_plans`, and `LocalStorage`.

```python
from __future__ import annotations

import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.adapters.storage.local import LocalStorage
from tests.api.test_plan_gaps import setup_two_file_library
from tests.api.test_plans import create_confirmed_plan


def set_concurrency(client: TestClient, library_id: int, value: int) -> None:
    response = client.patch(
        f"/api/v1/libraries/{library_id}",
        json={"execution_concurrency": value},
    )
    assert response.status_code == 200, response.text


def test_concurrency_one_runs_items_sequentially(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 1)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    original = service._execute_item
    lock = threading.Lock()
    active = 0
    max_active = 0

    def wrapped(*args, **kwargs):
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
        time.sleep(0.05)
        try:
            return original(*args, **kwargs)
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(service, "_execute_item", wrapped)
    summary = service.execute(plan_id)

    assert summary.status == "completed"
    assert summary.succeeded == 2
    assert max_active == 1


def test_concurrency_two_overlaps_items(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    original = service._execute_item
    lock = threading.Lock()
    active = 0
    max_active = 0

    def wrapped(*args, **kwargs):
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
        time.sleep(0.05)
        try:
            return original(*args, **kwargs)
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(service, "_execute_item", wrapped)
    summary = service.execute(plan_id)

    assert summary.status == "completed"
    assert summary.succeeded == 2
    assert max_active == 2


def test_series_sidecars_run_after_all_series_items(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    original_item = service._execute_item
    original_sidecar = service._execute_series_sidecar
    lock = threading.Lock()
    completed_items: list[int] = []
    sidecar_snapshots: list[int] = []

    def item_wrapper(*args, **kwargs):
        result = original_item(*args, **kwargs)
        with lock:
            completed_items.append(args[1].id)
        return result

    def sidecar_wrapper(*args, **kwargs):
        with lock:
            sidecar_snapshots.append(len(completed_items))
        return original_sidecar(*args, **kwargs)

    monkeypatch.setattr(service, "_execute_item", item_wrapper)
    monkeypatch.setattr(service, "_execute_series_sidecar", sidecar_wrapper)
    summary = service.execute(plan_id)

    assert summary.status == "completed"
    assert sidecar_snapshots == [2]


def test_cancel_stops_scheduling_new_items(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 1)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    calls = {"count": 0}

    def should_cancel() -> bool:
        calls["count"] += 1
        return calls["count"] > 1

    summary = service.execute(plan_id, should_cancel=should_cancel)

    assert summary.status == "canceled"
    assert summary.succeeded == 1
    detail = admin_client.get(f"/api/v1/plans/{plan_id}").json()["data"]
    assert detail["status"] == "canceled"
    assert [item["status"] for item in detail["items"]].count("pending") == 1


def test_item_failure_does_not_stop_other_items(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, plan = create_confirmed_plan(
        admin_client, library["id"], "rename_in_place"
    )

    service = admin_client.app.state.execute_service
    original = service._execute_item
    failing_id = plan["items"][0]["id"]

    def wrapped(*args, **kwargs):
        if args[1].id == failing_id:
            return "failed", "boom"
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "_execute_item", wrapped)
    summary = service.execute(plan_id)

    assert summary.status == "partial"
    assert summary.failed == 1
    assert summary.succeeded == 1


def test_concurrent_directory_creation_is_serialized(
    admin_client: TestClient, media_root: Path, monkeypatch
) -> None:
    library, _series = setup_two_file_library(admin_client, media_root)
    set_concurrency(admin_client, library["id"], 2)
    plan_id, _plan = create_confirmed_plan(
        admin_client, library["id"], "archive"
    )

    calls: list[str] = []
    lock = threading.Lock()
    original = LocalStorage.mkdir

    def counting_mkdir(self, path: str, exist_ok: bool = False) -> bool:
        with lock:
            calls.append(path)
        time.sleep(0.02)
        return original(self, path, exist_ok)

    monkeypatch.setattr(LocalStorage, "mkdir", counting_mkdir)
    summary = admin_client.app.state.execute_service.execute(plan_id)

    assert summary.status == "completed"
    counts: dict[str, int] = {}
    for path in calls:
        counts[path] = counts.get(path, 0) + 1
    assert counts
    assert all(count == 1 for count in counts.values())
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd backend && uv run pytest tests/api/test_execute_concurrency.py -v`
Expected: FAIL — `max_active` stays 1 or the sidecar snapshot is empty; `_ensure_dirs` does not accept a lock.

- [ ] **Step 3: Refactor `ExecuteService`**

Implement the shape described above in `backend/app/application/execute_service.py`. Keep the public `execute` signature. Use `threading.Lock` / `threading.Event` and `concurrent.futures.ThreadPoolExecutor`. Ensure:
- `_storage_for` returns `(library, source, storage)` and the old single caller is updated.
- `series_cache` is fully preloaded; remove lazy mutation during the pool.
- `_execute_item` and `_ensure_dirs` accept `dir_lock`.
- `progress` is called under `state_lock` with a monotonically increasing `done`.
- The final status logic is unchanged for non-canceled runs.
- Unexpected task exceptions re-raise inside the existing outer `try`; the outer `except` owns the `failed` transition.

- [ ] **Step 4: Run the new tests**

Run: `cd backend && uv run pytest tests/api/test_execute_concurrency.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Run the existing execution tests**

Run: `cd backend && uv run pytest tests/api/test_plans.py tests/api/test_plan_series_sidecars.py tests/api/test_plan_gaps.py -v`
Expected: PASS — no regressions in sequential behavior.

- [ ] **Step 6: Commit**

```bash
git add backend/app/application/execute_service.py backend/tests/api/test_execute_concurrency.py
git commit -m "feat(backend): execute plan items concurrently"
```

---

### Task 8: OpenList 并发安全

**Files:**
- Modify: `backend/app/adapters/storage/openlist.py`
- Test: `backend/tests/unit/test_openlist_storage.py`

**Interfaces:**
- Produces: `OpenListStorage._provider_cache` guarded by a `threading.Lock`; no public signature change.

- [ ] **Step 1: Write the failing test**

```python
from __future__ import annotations

import threading
import time

import httpx

from app.adapters.storage.openlist import OpenListStorage


class FakeClient:
    def __init__(self) -> None:
        self.calls = 0
        self.lock = threading.Lock()

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        with self.lock:
            self.calls += 1
        time.sleep(0.02)
        return httpx.Response(200, json={"code": 200, "data": {"provider": "quark"}})


def test_provider_lookup_is_cached_across_threads() -> None:
    client = FakeClient()
    storage = OpenListStorage(base_url="http://openlist", token="t", client=client)
    barrier = threading.Barrier(8)
    results: list[bool] = []
    lock = threading.Lock()

    def worker() -> None:
        barrier.wait()
        value = storage._uploads_directly("/media/poster.jpg")
        with lock:
            results.append(value)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results == [True] * 8
    assert client.calls == 1
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && uv run pytest tests/unit/test_openlist_storage.py -v`
Expected: FAIL — `client.calls` is greater than 1 because every thread misses the cache.

- [ ] **Step 3: Add the lock**

In `OpenListStorage.__init__`, add `self._provider_lock = threading.Lock()`. In `_provider_for`, wrap the cache check, request, and cache write in `with self._provider_lock:`.

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && uv run pytest tests/unit/test_openlist_storage.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/adapters/storage/openlist.py backend/tests/unit/test_openlist_storage.py
git commit -m "fix(backend): serialize OpenList provider lookups"
```

---

### Task 9: 前端类型与 OpenAPI

**Files:**
- Modify: `frontend/openapi.json` (generated)
- Modify: `frontend/src/api/schema.d.ts` (generated)
- Modify: `frontend/src/domain/library.ts`
- Test: `frontend/tests/unit/domain-library.spec.ts`

**Interfaces:**
- Produces:
  - `DEFAULT_WRITE_OPTIONS` / `defaultWriteOptions()`
  - `writeOptionsSchema`
  - `type WriteOptions`
  - `Library.execution_concurrency: number`
  - `Library.write_options: WriteOptions`
  - `writeOptionsEqual(a: WriteOptions, b: WriteOptions): boolean`

- [ ] **Step 1: Regenerate the OpenAPI types**

From `frontend/` run: `pnpm openapi`
Expected: `openapi.json` and `src/api/schema.d.ts` update with `execution_concurrency` and `write_options`.

- [ ] **Step 2: Add the failing domain test**

Append to `frontend/tests/unit/domain-library.spec.ts`:

```typescript
it("defaults execution settings for older payloads", () => {
  const parsed = librarySchema.parse(library);
  expect(parsed.execution_concurrency).toBe(4);
  expect(parsed.write_options).toEqual(defaultWriteOptions());
});

it("parses custom execution settings", () => {
  const parsed = librarySchema.parse({
    ...library,
    execution_concurrency: 8,
    write_options: {
      nfo: false,
      images: {
        enabled: true,
        poster: false,
        fanart: true,
        season_poster: true,
        thumb: false,
      },
    },
  });
  expect(parsed.execution_concurrency).toBe(8);
  expect(parsed.write_options.images.poster).toBe(false);
  expect(parsed.write_options.images.fanart).toBe(true);
});

it("compares write options by value", () => {
  expect(writeOptionsEqual(defaultWriteOptions(), defaultWriteOptions())).toBe(true);
  expect(
    writeOptionsEqual(defaultWriteOptions(), {
      ...defaultWriteOptions(),
      nfo: false,
    }),
  ).toBe(false);
});
```

- [ ] **Step 3: Run the test to verify it fails**

Run: `cd frontend && pnpm vitest run tests/unit/domain-library.spec.ts`
Expected: FAIL — `defaultWriteOptions` / `writeOptionsEqual` are not exported.

- [ ] **Step 4: Implement the schemas and helpers**

In `frontend/src/domain/library.ts`:

```typescript
export function defaultWriteOptions(): WriteOptions {
  return {
    nfo: true,
    images: {
      enabled: true,
      poster: true,
      fanart: true,
      season_poster: true,
      thumb: true,
    },
  };
}

export const writeOptionsSchema = z.looseObject({
  nfo: z.boolean().default(true),
  images: z
    .looseObject({
      enabled: z.boolean().default(true),
      poster: z.boolean().default(true),
      fanart: z.boolean().default(true),
      season_poster: z.boolean().default(true),
      thumb: z.boolean().default(true),
    })
    .default(defaultWriteOptions().images),
});

export type WriteOptions = z.infer<typeof writeOptionsSchema>;

export function writeOptionsEqual(a: WriteOptions, b: WriteOptions): boolean {
  return (
    a.nfo === b.nfo &&
    a.images.enabled === b.images.enabled &&
    a.images.poster === b.images.poster &&
    a.images.fanart === b.images.fanart &&
    a.images.season_poster === b.images.season_poster &&
    a.images.thumb === b.images.thumb
  );
}
```

Add to `librarySchema`:

```typescript
  execution_concurrency: z.number().int().min(1).max(16).default(4),
  write_options: writeOptionsSchema.default(defaultWriteOptions()),
```

Update the fixture in `frontend/tests/unit/domain-library.spec.ts`: add `execution_concurrency: 4` and `write_options: defaultWriteOptions()`.

The `Library` output type is now strict, so every test fixture typed as `Library` must include the two fields. Find them with:

```bash
cd frontend && grep -rln ": Library = {" tests
```

Add `execution_concurrency: 4` and `write_options: defaultWriteOptions()` to each base literal (spreads such as `{ ...library, ... }` inherit them). `pnpm typecheck` enumerates any miss.

Also update the untyped `validLibrary` fixture in `frontend/tests/unit/api-libraries.spec.ts` with the same two fields; its `toEqual` assertion parses through `librarySchema` and will otherwise see the new defaulted keys.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `cd frontend && pnpm vitest run tests/unit/domain-library.spec.ts tests/unit/api-libraries.spec.ts`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add frontend/openapi.json frontend/src/api/schema.d.ts \
  frontend/src/domain/library.ts frontend/tests/unit/domain-library.spec.ts
git commit -m "feat(frontend): type library execution settings"
```

---

### Task 10: 库设置抽屉 UI

**Files:**
- Modify: `frontend/src/components/libraries/LibrarySettingsDrawer.vue`
- Modify: `frontend/src/i18n/zh-CN.json`
- Test: `frontend/tests/component/library-settings-drawer.spec.ts`

**Interfaces:**
- Consumes: `Library.execution_concurrency`、`Library.write_options`、`writeOptionsEqual`、`defaultWriteOptions`.
- Produces: a new "写入与执行" section; saves `execution_concurrency` and the full `write_options` when changed.

- [ ] **Step 1: Update the test fixture and add failing tests**

In `frontend/tests/component/library-settings-drawer.spec.ts`, add to `makeLibrary`:

```typescript
    execution_concurrency: 4,
    write_options: {
      nfo: true,
      images: {
        enabled: true,
        poster: true,
        fanart: true,
        season_poster: true,
        thumb: true,
      },
    },
```

Add tests:

```typescript
it("prefills execution settings", async () => {
  await mountDrawer(
    makeLibrary({
      execution_concurrency: 8,
      write_options: {
        nfo: false,
        images: {
          enabled: false,
          poster: false,
          fanart: true,
          season_poster: true,
          thumb: true,
        },
      },
    }),
  );

  expect(inputFor("settings-concurrency").value).toBe("8");
  expect(inputFor("settings-write-nfo").checked).toBe(false);
  expect(inputFor("settings-write-images").checked).toBe(false);
  expect(inputFor("settings-write-poster").checked).toBe(false);
  expect(inputFor("settings-write-poster").disabled).toBe(true);
});

it("saves concurrency and the full write options when changed", async () => {
  await mountDrawer(makeLibrary());
  await setInput("settings-concurrency", "2");
  inputFor("settings-write-nfo").checked = false;
  inputFor("settings-write-nfo").dispatchEvent(new Event("change", { bubbles: true }));
  await nextTick();
  await save();

  expect(librariesApi.updateLibrary).toHaveBeenCalledWith(10, {
    execution_concurrency: 2,
    write_options: {
      nfo: false,
      images: {
        enabled: true,
        poster: true,
        fanart: true,
        season_poster: true,
        thumb: true,
      },
    },
  });
});

it("rejects concurrency outside 1-16 without calling the API", async () => {
  await mountDrawer(makeLibrary());
  await setInput("settings-concurrency", "17");
  await save();

  expect(document.body.textContent).toContain("执行并发必须是 1 到 16 的整数。");
  expect(librariesApi.updateLibrary).not.toHaveBeenCalled();
});

it("keeps sub-toggle values when image writing is disabled", async () => {
  await mountDrawer(makeLibrary());
  inputFor("settings-write-images").checked = false;
  inputFor("settings-write-images").dispatchEvent(new Event("change", { bubbles: true }));
  await nextTick();

  expect(inputFor("settings-write-poster").disabled).toBe(true);
  expect(inputFor("settings-write-poster").checked).toBe(true);
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd frontend && pnpm vitest run tests/component/library-settings-drawer.spec.ts`
Expected: FAIL — controls and test ids do not exist.

- [ ] **Step 3: Implement the drawer section**

In `frontend/src/components/libraries/LibrarySettingsDrawer.vue`:
- Import `writeOptionsEqual` and `type WriteOptions` from `@/domain/library`.
- Add refs: `nfoWrite`, `imageWrite`, `posterWrite`, `fanartWrite`, `seasonPosterWrite`, `thumbWrite`, `concurrency`, `concurrencyError`.
- In `reset()`, copy from `props.library.write_options` and `String(props.library.execution_concurrency)`, and clear `concurrencyError`.
- In `save()`, before building `changes`, validate:
  ```typescript
  const concurrencyValue = Number(concurrency.value);
  concurrencyError.value =
    Number.isInteger(concurrencyValue) && concurrencyValue >= 1 && concurrencyValue <= 16
      ? ""
      : t("library.writeOptions.executionConcurrencyInvalid");
  if (concurrencyError.value) return;
  ```
- Build the full write options object:
  ```typescript
  const writeOptions: WriteOptions = {
    nfo: nfoWrite.value,
    images: {
      enabled: imageWrite.value,
      poster: posterWrite.value,
      fanart: fanartWrite.value,
      season_poster: seasonPosterWrite.value,
      thumb: thumbWrite.value,
    },
  };
  if (concurrencyValue !== props.library.execution_concurrency) {
    changes.execution_concurrency = concurrencyValue;
  }
  if (!writeOptionsEqual(writeOptions, props.library.write_options)) {
    changes.write_options = writeOptions;
  }
  ```
- Render a section heading `{{ t("library.writeOptions.sectionTitle") }}`, the NFO checkbox, the images checkbox, four sub-checkboxes with `:disabled="!imageWrite"`, and the concurrency field with a hint.
- Put each checkbox's `data-testid` on a wrapping `<label>` that contains the `<input type="checkbox">`, so the existing `inputFor` test helper (`[data-testid] input`) resolves it. Use the ids from the tests.
- Add styles consistent with the existing form (reuse `settings__check`, `settings__note`, `settings__error`).

- [ ] **Step 4: Add i18n keys**

Add under `library` in `frontend/src/i18n/zh-CN.json`:

```json
    "writeOptions": {
      "sectionTitle": "写入与执行",
      "nfo": "写入元数据（NFO）",
      "images": "写入图片",
      "poster": "剧集海报",
      "fanart": "剧集背景图",
      "seasonPoster": "季海报",
      "thumb": "单集缩略图",
      "executionConcurrency": "执行并发",
      "executionConcurrencyHint": "同时处理的计划条目数，范围 1–16；网盘库实际上限为 4。",
      "executionConcurrencyInvalid": "执行并发必须是 1 到 16 的整数。"
    },
```

- [ ] **Step 5: Run the tests**

Run: `cd frontend && pnpm vitest run tests/component/library-settings-drawer.spec.ts tests/unit/i18n.spec.ts`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/libraries/LibrarySettingsDrawer.vue \
  frontend/src/i18n/zh-CN.json \
  frontend/tests/component/library-settings-drawer.spec.ts
git commit -m "feat(frontend): edit execution settings in library drawer"
```

---

### Task 11: ADR、文档与全量验证

**Files:**
- Create: `docs/adr/0011-execution-concurrency.md`
- Modify: `docs/requirements.md`
- Modify: `docs/backend-design.md`
- Modify: `docs/frontend-design.md`

**Interfaces:**
- No code interfaces; documents the decisions from the spec.

- [ ] **Step 1: Write the ADR**

Create `docs/adr/0011-execution-concurrency.md` with:
- **Context:** 执行当前是单线程串行；库级并发设置需要定义并行单元、取消、撤销、OpenList 上限与设置读取时机。
- **Decision:** 条目级并行 + 剧集屏障；撤销串行；取消在条目边界生效；OpenList 实际并发 `min(值, 4)`；并发值执行时读取；写入开关在计划生成时快照。
- **Consequences:** 操作记录顺序不再确定；撤销按条目校验；`N=1` 保持旧顺序；默认并发 4 改变升级后的执行顺序；目录创建需要互斥锁。

- [ ] **Step 2: Update the requirements**

In `docs/requirements.md`:
- Amend FR-L03 to state that the library-level metadata config includes NFO and image write switches (with image sub-switches).
- Add FR-L07: “库级执行并发设置（1–16，默认 4；OpenList 实际取 min(值, 4)）” with M1 and acceptance “同一计划并发 1 与并发 N 结果一致（顺序除外）；失败与取消语义不变”.
- Add FR-L08: “库级 NFO / 图片写入开关；关闭的产物不进入计划、不下载、不写入”.

- [ ] **Step 3: Update the backend design**

In `docs/backend-design.md`:
- Add the two `libraries` fields to the library aggregate section.
- Add a row to the concurrency table: “执行条目并发 | 库级 1–16，默认 4；OpenList `min(值, 4)`”.
- Clarify that the task runner processes one task at a time and the new pool parallelizes items within one execute task.
- Note that write options are snapshotted into plan sidecars at plan generation.

- [ ] **Step 4: Update the frontend design**

In `docs/frontend-design.md`, add to the library detail settings description: the “编辑” drawer now has a “写入与执行” section with NFO / image switches (four sub-switches disabled when images are off) and execution concurrency 1–16 with the OpenList cap hint.

- [ ] **Step 5: Run the full backend verification**

Run:

```bash
cd backend
uv run pytest
uv run ruff check .
uv run mypy app
```

Expected: all tests pass; ruff and mypy clean.

- [ ] **Step 6: Run the full frontend verification**

Run:

```bash
cd frontend
pnpm typecheck
pnpm test
pnpm lint
pnpm check:openapi
```

Expected: typecheck, tests, lint and OpenAPI drift check all pass. `pnpm check:openapi` must leave no diff after regeneration.

- [ ] **Step 7: Commit**

```bash
git add docs/adr/0011-execution-concurrency.md \
  docs/requirements.md docs/backend-design.md docs/frontend-design.md
git commit -m "docs: record execution concurrency decision"
```

