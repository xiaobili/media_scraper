# STRM 镜像生成 · 设计说明

| 项 | 内容 |
| --- | --- |
| 状态 | 已确认（2026-12-02） |
| 术语 | 见 [`GLOSSARY.md`](../../GLOSSARY.md) |
| 需求基线 | [`docs/requirements.md`](../requirements.md) |
| 关键决策 | [`docs/adr/0013-strm-mirror-generation.md`](../adr/0013-strm-mirror-generation.md) |
| 实施计划 | [`docs/superpowers/plans/2026-12-02-strm-mirror-generation.md`](../superpowers/plans/2026-12-02-strm-mirror-generation.md) |

---

## 1. 范围

为 OpenList 源媒体库生成 STRM 镜像，让 Jellyfin / Emby 通过播放直链访问网盘视频。

范围内：

- 仅 **OpenList 源**、**电视剧 / 动漫** 媒体库。
- 两种互斥的镜像目标：**本地镜像目录**、**OpenList 镜像目录**。
- 库级镜像配置、独立的 STRM 计划（预览 / 确认 / 执行 / 撤销）。
- 可选写入 NFO、海报、背景图、季海报、单集缩略图。
- 全量对账：新增、更新、删除（仅限本工具登记产物）。

非目标：

- 本地源媒体库生成 STRM。
- 电影库（等 M3 的 `movie.nfo` 与电影命名）。
- 外挂字幕跟随、视频转码、下载。
- 清洗命名模板；镜像严格保持源目录与原始文件名。
- 重新刮削后自动刷新 NFO / 图片。
- 定时自动同步；M4 再考虑调度。

---

## 2. 术语

已写入 `GLOSSARY.md`：**STRM 文件**、**播放直链**、**STRM 镜像**、**镜像目标**、**镜像路径**、**本地镜像目录**、**OpenList 镜像目录**、**STRM 生成**、**镜像产物**、**镜像产物登记**、**STRM 计划**。

---

## 3. 模式与目标

| 模式 | 镜像目标 | 目标端点 |
| --- | --- | --- |
| `local_mirror` | **本地镜像目录** | 必须是一个本地媒体源端点内的目录 |
| `openlist_mirror` | **OpenList 镜像目录** | 必须是一个 OpenList 端点内的目录，可为源端点自身 |

约束：

- 一个媒体库只启用一种模式；同一目标端点上的镜像根不得互相重叠，也不得与任何媒体库根重叠。
- 镜像目标绑定已注册端点；执行时只要求目标端点可写，源库只读不影响 STRM。
- 修改模式、目标端点或镜像根前，必须先清理当前镜像，或显式选择“保留旧文件并解除登记”。
- 删除媒体库前同样要求清理或保留并解除登记；删除被引用为镜像目标的端点时拒绝。

---

## 4. 镜像布局

- **忠实镜像**：镜像路径 = 源文件相对于媒体库根路径的目录与原始文件名，仅扩展名替换为 `.strm`；镜像根下不加库名前缀。
- 一个媒体文件一个 `.strm`；多集单元名为 `S01E01-E02.strm`。
- 分集 NFO / 缩略图与 `.strm` 同目录、同主名：`01.strm` → `01.nfo`、`01-thumb.jpg`。
- `tvshow.nfo`、`poster.jpg`、`fanart.jpg` 位于镜像中的剧集目录；季海报位于季目录。
- 剧集无独立目录（文件直接位于库根）时，只写分集级产物。
- 仅 `matched` / `locked` 剧集进入镜像；`unrecognized` / `unmatched` 不产出。
- 源文件仍在索引中、但匹配被清除时，已登记产物**保留**，在预览中标为“等待重新匹配”。

---

## 5. 播放直链

- 配置在**源 OpenList 端点级**：公开基址（可不同于 API 基址）+ URL 模板。
- 默认模板 `{base}/d/{path}`；`{base}` 无尾斜杠，`{path}` 为按段 URL 编码、无前导斜杠的源文件绝对路径。
- `.strm` 内容：UTF-8 无 BOM，单行播放直链 + 换行。
- 不使用 `/api/fs/get` 的短期 `raw_url`。
- 提供「测试直链」：对库内一个已匹配文件生成直链，发送 `HEAD`，失败回退 `GET Range: bytes=0-0`；只提示，不阻断保存。

---

## 6. 写入开关

独立于媒体库现有 `write_options`：

| 开关 | 默认 | 产物 |
| --- | --- | --- |
| `nfo` | 开 | 分集 NFO + `tvshow.nfo` |
| `poster` | 开 | `poster.jpg` |
| `fanart` | 关 | `fanart.jpg` |
| `season_poster` | 关 | `seasonNN-poster.jpg` |
| `thumb` | 关 | `<主名>-thumb.jpg` |

- 关闭开关后，下次 STRM 计划删除该类型已登记产物（预览、确认、可撤销）。
- NFO / 图片只在缺失时创建；重新刮削、换匹配、标题变化不重写。
- 镜像开启缩略图时，分集 NFO 的 `<thumb>` 写本地相对文件名；剧集 NFO 引用沿用现有逻辑。

---

## 7. STRM 计划与对账

- 独立的 STRM 计划类型，走现有预览 / 确认 / 执行 / 撤销流程；计划页用模式徽标区分。
- 默认整库；可选 `series_ids` 子集。
- **始终人工确认**，不受库级「自动执行」影响。
- 全量对账：
  - 新增缺失产物；
  - 更新内容变化的已登记 `.strm`；
  - 源文件从索引消失或镜像路径变化时删除已登记产物；
  - 关闭写入开关时删除对应类型已登记产物；
  - 删除后清理本工具创建的空目录。
- 安全边界：
  - 只更新 / 删除**镜像产物登记**中的文件；
  - 用户自建 `.strm`、未登记文件、被外部修改过的已登记文件一律跳过并在预览标冲突；
  - 计划生成读取镜像目标；目标不可达则整次生成失败，不产生半成品计划。
- 执行顺序：建目录 → 写 `.strm` → 写 NFO → 写图片。
- `.strm` 写入成功即条目基本成功；NFO / 图片失败记部分成功，不回滚 `.strm`。

---

## 8. 撤销

- 撤销新建：删除产物。
- 撤销更新：恢复上一版 `.strm` 内容。
- 撤销删除：重建产物（内容来自登记快照）。
- NFO / 图片按登记删除。
- 撤销作为新的撤销计划记录，可追溯；操作日志只追加。

---

## 9. 数据模型（提案）

| 变更 | 说明 |
| --- | --- |
| `source_endpoints.strm_base_url` | 公开基址，可空；空时回退到 `base_url` |
| `source_endpoints.strm_url_template` | URL 模板，可空，默认 `{base}/d/{path}` |
| `libraries.strm_json` | 镜像配置：`{mode, endpoint_id, root_path, write_options}`；空表示未启用 |
| `strm_artifacts` | 镜像产物登记：`id, library_id, endpoint_id, series_id, kind, source_path, dst_path, dst_path_key, content_sha256, content_text, source_url, size_bytes, mtime_ms, state, created_at_ms, updated_at_ms`；`UNIQUE(library_id, dst_path_key)` |
| `plans.kind` / `mode` | 增加 `strm` 计划类型与 `local_mirror` / `openlist_mirror` 两种镜像模式 |
| `plan_items.action` | 增加 `strm`；条目内的新建 / 更新 / 删除 / 冲突记录在 `sidecar_json.strm.changes` |

- 路径比较复用 `path_key`（NFC + casefold + 分隔符归一化）。
- 任务类型复用现有 `plan` / `execute` / `undo`，以计划类型区分 STRM。
- 迁移只做加法与 `plans` / `plan_items` 的 CHECK 扩展；存量库升级后 `strm_json` 为空，不启用。

---

## 10. API（提案）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| PATCH | `/api/v1/sources/{id}` | 增加 `strm_base_url`、`strm_url_template` |
| POST | `/api/v1/sources/{id}/strm-test` | 测试直链（body：`path`） |
| GET | `/api/v1/libraries/{id}/strm` | 读取镜像配置与产物计数 |
| PUT | `/api/v1/libraries/{id}/strm` | 整体替换镜像配置；body 含 `keep_old_artifacts` |
| DELETE | `/api/v1/libraries/{id}/strm` | 清除镜像配置；query 含 `keep_old_artifacts` |
| POST | `/api/v1/libraries/{id}/strm-plans` | 生成 STRM 计划（body：`series_ids?`） |
| POST | `/api/v1/libraries/{id}/strm/cleanup-plans` | 生成清理当前镜像的计划 |

- 计划查询 / 详情接口返回 `kind`、`mode`、STRM 条目与产物信息。
- 任务类型复用 `plan` / `execute` / `undo`，以计划 `kind` 区分。
- 所有响应遵循现有包络、分页与 OpenAPI 约定。

---

## 11. 前端

- 媒体库详情页新增「STRM 镜像」设置区：模式、目标端点、镜像根、写入开关；源端点侧配置公开基址 / URL 模板 / 测试直链。
- 「生成 STRM 计划」按钮；未配置或不支持时禁用并说明原因。
- 计划页与计划详情：模式徽标、源路径、`.strm` 目标、播放直链、NFO / 图片产物、新建 / 更新 / 删除 / 冲突状态。
- 修改镜像目标、删除库、删除端点时给出清理 / 解除登记提示。
- 所有文案走 i18n key，默认中文。

---

## 12. 兼容与迁移

- 存量媒体库升级后不自动启用 STRM；`strm_json` 为空。
- 现有 rename/archive 计划、写入开关、撤销逻辑不受影响。
- 电影库不显示 STRM 入口。
- 迁移只新增表 / 列与枚举值，不修改既有数据。

---

## 13. 风险

- OpenList 直链鉴权：若媒体服务器无法匿名访问 `/d/`，需要在 OpenList 侧放开权限或使用可配置模板；测试直链用于提前发现。
- 大镜像目录对账：列表与登记比对需要分页；仅对已登记产物做内容 / 大小 / 时间校验，避免逐文件下载。
- 用户手工修改：登记哈希 + 大小 / 修改时间检测外部改动，冲突一律跳过。
- 路径冲突：大小写不敏感 / Unicode 归一化按现有 `path_key` 规则检出。
