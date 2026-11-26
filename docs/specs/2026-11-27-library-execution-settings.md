# 媒体库执行并发与写入开关 · 设计说明

| 项 | 内容 |
| --- | --- |
| 状态 | 已确认（2026-11-27） |
| 术语 | 见 [`GLOSSARY.md`](../../GLOSSARY.md) |
| 需求基线 | [`docs/requirements.md`](../requirements.md) |
| 实施计划 | [`docs/superpowers/plans/2026-11-27-library-execution-settings.md`](../superpowers/plans/2026-11-27-library-execution-settings.md) |

---

## 1. 范围

本次只做两件事：

1. 媒体库级**执行并发**设置。
2. 媒体库级 **NFO 写入 / 图片写入**开关。

明确不做：

- 命名模板功能不改（现有入口已可用）。
- 不设库级默认重命名模式；归档 / 原地仍按计划选择。
- 撤销保持串行。
- 多集"只写第一集"开关不做。
- 创建向导不暴露新设置。
- 电影模板保持不变。

---

## 2. 领域术语

已写入 `GLOSSARY.md`：

- **NFO 写入**：媒体库级开关，决定执行计划是否生成并写入 NFO 产物；关闭不影响刮削与审核展示。
- **图片写入**：媒体库级开关，决定执行计划是否下载并写入图片产物，下分剧集海报、剧集背景、季海报、单集缩略图四个子开关。
- **执行并发**：媒体库级设置，限定一次执行计划中同时处理的计划条目数量上限。

---

## 3. 数据模型

`libraries` 表新增两列：

```sql
execution_concurrency INTEGER NOT NULL DEFAULT 4
  CHECK (execution_concurrency BETWEEN 1 AND 16),
write_options_json    TEXT NOT NULL DEFAULT '{}'
  CHECK (json_valid(write_options_json))
```

- 领域模型 `Library` 增加 `execution_concurrency: int = 4` 与 `write_options: dict[str, object] = {}`。
- `write_options_json` 为空对象表示全部开启；读取时合并默认值，存储时只保留与默认不同的项。
- 解析后的完整结构：

```json
{
  "nfo": true,
  "images": {
    "enabled": true,
    "poster": true,
    "fanart": true,
    "season_poster": true,
    "thumb": true
  }
}
```

---

## 4. API

- `LibraryCreate` / `LibraryUpdate` 增加：
  - `execution_concurrency: int | None`（1–16）
  - `write_options: LibraryWriteOptions | None`
- `LibraryOut` 增加：
  - `execution_concurrency`（存储值）
  - `write_options`（**已合并默认值的完整结构**）
- `PATCH` 对 `write_options` **整体替换**，不深合并；省略的键按默认值（开启）处理。前端在任一开关变化时提交完整结构。
- 只读媒体库仍可修改这些设置；执行入口本就被禁用。

---

## 5. 计划生成（写入开关在此生效）

`build_plan` 读取解析后的写入开关：

| 开关 | 效果 |
| --- | --- |
| `nfo=false` | 不生成分集 NFO 与 `tvshow.nfo` 产物 |
| `images.enabled=false` | 不生成任何图片产物（海报、背景、季海报、缩略图），也不下载图片 |
| 单个图片子开关关闭 | 只省略对应图片产物 |
| `nfo=true` 但图片关闭 | `tvshow.nfo` 省略 `thumb` / `fanart` 字段 |

- 被关闭的产物不进入计划、不下载、不写入。
- 元数据刮削照常，审核页不受影响。
- 开关在**生成计划时快照**：改开关后旧计划不变，需重新生成。
- 已有同名文件仍按现状跳过。

---

## 6. 执行并发

- 执行开始时读取当前 `execution_concurrency`；OpenList 实际取 `min(值, 4)`，本地取 1–16。
- **条目级并行 + 剧集屏障**：不同单集可同时处理；某剧全部条目结束后，再执行该剧的剧集级产物。
- `N=1` 时严格退化为现有串行顺序。
- 失败隔离：单条失败不阻断其他条目；计划 `partial`，可只重跑失败项。
- 取消：不再调度新条目，在跑条目完成并如实记录。
- 操作记录顺序不再确定；撤销仍逐条校验、逐条反向恢复。
- 撤销串行；同一计划同一时间只允许一个执行 / 撤销任务。
- `ThreadPoolExecutor` 上限为 `min(N, 计划条目数)`；同一剧集目录的创建用执行级互斥锁串行化。

---

## 7. 前端

扩展现有 `LibrarySettingsDrawer`（"编辑"抽屉），新增"写入与执行"分区：

- NFO 写入：开关。
- 图片写入：总开关 + 海报 / 背景图 / 季海报 / 单集缩略图四个子开关；总开关关闭时子开关禁用但保留原值。
- 执行并发：1–16 数字输入；提示"网盘库实际上限为 4"。
- 只提交变更字段；任一开关变化时提交完整 `write_options`。
- 所有文案走 i18n key，默认中文。

---

## 8. 兼容与迁移

- 存量库升级后自动获得：并发 4、NFO / 图片全开。
- 升级后执行默认并行，操作记录顺序不再与旧版一致；希望保持旧行为可把并发设为 1。
- 旧计划不受写入开关影响（产物已在生成时固化）；并发按执行时的当前设置生效。
- 无数据回填。

---

## 9. 风险

- 并发收益主要来自 OpenList HTTP 与图片下载；本地重命名本身很快。
- SQLite 写锁会串行化数据库写入，但不影响文件操作并发。
- OpenList 客户端的 `_provider_cache` 需要加锁；其余适配器为无状态或使用线程安全的 `httpx.Client`。
- 同一剧集目录的并发创建需要执行级目录锁。
- 默认并发 4 会改变现有执行顺序，需在发布说明中写明。
