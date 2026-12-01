# 媒体库整理与刮削工具 · 需求文档

| 项 | 内容 |
| --- | --- |
| 文档版本 | v1.0 |
| 日期 | 2026-11-25 |
| 状态 | 需求基线（基于三轮需求访谈确认） |
| 输入 | `media_scaper.drawio.svg`、`openlist_api_llm.txt`、三轮需求问答 |
| 术语 | 见 [`GLOSSARY.md`](../GLOSSARY.md) |
| 后端设计 | 见 [`docs/backend-design.md`](./backend-design.md) |
| 数据库 DDL | 见 [`docs/db/schema.sql`](./db/schema.sql) |
| 关键决策 | 见 [`docs/adr/`](./adr/) |

---

## 1. 背景与目标

影视剧下载后，文件名格式五花八门：

- `Breaking.Bad.S01E01.1080p.BluRay.x264.mkv`
- `绝命毒师 第1季 第02集.mp4`
- `s01e03.pilot.hdtv.mkv`
- `01.mp4`、`01-4k.mp4`、`01~4k.mp4`

媒体服务器（Plex / Emby / Jellyfin）依赖规范的文件名与目录结构才能正确识别；同时，本地缺少简介、海报、分集标题等元数据。

本工具提供一个自托管的 Web 应用，完成两件事：

1. **重命名**：从文件名与目录名解析剧名、年份、季、集，按统一规则重命名，或整理归档到标准目录结构。
2. **刮削**：从 TMDB / Bangumi 获取剧集与单集元数据，生成 NFO 与图片，写入媒体库。

同时支持两类媒体源：**本地文件系统**与 **OpenList 网盘**。

### 1.1 成功标准

- 常见中英文剧集文件名与动漫文件名可被正确解析；无法解析的文件被隔离，不误执行。
- 生成的目录、文件名、NFO 与图片可被 Jellyfin、Emby 正确识别；Plex 依赖目录与文件名识别（Plex 原生不读取 NFO）。
- 任何写入都可预览、可撤销；执行过程零意外覆盖、零数据丢失。
- 本地与 OpenList 两类媒体源具备一致的扫描、匹配、刮削与重命名体验。
- 单库 5 万文件的规模下，扫描、匹配与写入可完成且进度可见。

---

## 2. 用户与场景

### 2.1 目标用户

自建媒体库的个人或家庭管理员，具备：

- 一台可运行 Docker 的服务器 / NAS，或一台常开主机；
- 一个或多个本地媒体目录，和 / 或一个 OpenList 实例；
- TMDB API Key（可选 Bangumi Access Token）。

系统为**单管理员**应用，不提供多用户与权限体系。

### 2.2 核心场景

- **S1 初次接入**：添加媒体源端点 → 测试连接与写入预检 → 创建媒体库 → 全库扫描 → 在审核工作台确认匹配 → 生成执行计划 → 预览 → 执行 → 检查结果。
- **S2 追更**：定时或手动扫描新增文件 → 自动解析与匹配 → 审核低置信度条目 → 执行归档与刮削。
- **S3 纠错**：发现某剧匹配错误 → 手动搜索或输入 TMDB / Bangumi ID → 批量应用到整部剧 → 重新生成执行计划。
- **S4 整理迁移**：把散乱目录整理为标准剧集结构，同时补齐 NFO 与海报。
- **S5 撤销误操作**：发现某次批量重命名或归档不合适 → 在历史中撤销该批次。

---

## 3. 范围

### 3.1 范围内

- 媒体类型：电视剧（M1）、动漫（M2）、电影（M3）。
- 媒体源：本地目录、OpenList 实例（可多实例）。
- 扫描：全库扫描、分目录扫描、增量扫描、手动触发；定时扫描在 M4。
- 解析、匹配（TMDB / Bangumi）、刮削、NFO 与图片生成。
- 原地重命名、整理归档、执行计划预览、执行、撤销。
- 单管理员登录、凭据加密、操作历史。
- Docker Compose 部署。

### 3.2 非目标

- 视频播放、转码、下载或离线下载。
- 直接调用 Plex / Emby / Jellyfin 的 API（只保证文件系统层面的兼容）。
- 多用户、角色与权限体系。
- 音乐、有声书、电子书等非影视媒体。
- 视频内容分析（远程视频不下载，不使用 ffprobe 提取内嵌字幕或技术信息）。
- 跨媒体源端点的移动（本地 ↔ OpenList、实例 A ↔ 实例 B）。
- 自动删除媒体文件；撤销只会删除本工具在执行中新建的文件。
- 字幕内容匹配与自动翻译；M1 仅列出外挂字幕，M4 支持跟随重命名。

---

## 4. 概念模型

```mermaid
erDiagram
    SOURCE_ENDPOINT ||--o{ LIBRARY : hosts
    LIBRARY ||--o{ SERIES : contains
    LIBRARY ||--o{ MEDIA_FILE : indexes
    SERIES ||--o{ SEASON : has
    SEASON ||--o{ EPISODE : has
    SERIES ||--o{ MEDIA_FILE : groups
    SERIES }o--|| METADATA_SUBJECT : matched_to

    METADATA_SUBJECT {
        string provider "tmdb | bangumi"
        string subject_id
        string title
    }
    SOURCE_ENDPOINT {
        string type "local | openlist"
        string base_url
        bool writable
    }
    LIBRARY {
        string root_path
        string media_type "tv | anime | movie"
        string default_provider
        string language
    }
    SERIES {
        string folder_path
        string parsed_title
        int year
        float confidence
    }
    MEDIA_FILE {
        string path
        int size
        datetime mtime
        int episode_start
        int episode_end
    }
```

关系说明：

- 一个**媒体源端点**可承载多个**媒体库**；一个媒体库只属于一个端点、只有一个根路径、一种媒体类型。
- 一个媒体库包含多个**剧集**；剧集是匹配与刮削的单位。
- 剧集包含**季**与**单集**；一个**媒体文件**可承载一个单集，也可是一个**多集单元**。
- 电影在 M3 中同样表现为一个剧集实体，但不含季与多集，仅含一个单集。

---

## 5. 功能需求

优先级以里程碑表示：**M1** = 电视剧 + 本地 + OpenList；**M2** = 动漫 + Bangumi；**M3** = 电影；**M4** = 增强项。

### 5.1 系统与访问（FR-A）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-A01 | 首次启动进入初始化向导，创建唯一管理员账号并设置密码 | M1 | 未初始化时除 `/api/v1/setup` 外的业务接口不可用 |
| FR-A02 | 管理员登录 / 登出；会话使用 HttpOnly、SameSite=Lax Cookie | M1 | 未登录访问页面跳转登录；会话过期后 API 返回 401 |
| FR-A03 | 所有写操作校验 CSRF Token | M1 | 缺失或错误 Token 的写请求被拒绝 |
| FR-A04 | 登录失败限速（按 IP 与会话） | M1 | 连续失败后触发 429 与冷却时间 |
| FR-A05 | 支持显式关闭鉴权（配置项），开启时展示风险提示 | M1 | 关闭后无需登录；设置页持续显示警告 |
| FR-A06 | OpenList Token、TMDB Key、Bangumi Token 加密存储，UI 不回显明文 | M1 | 数据库中无明文；导出配置不含密钥 |
| FR-A07 | 密钥来自 `APP_SECRET`，未设置时自动生成 `data/secret.key`（权限 0600） | M1 | 重启后可解密既有凭据；密钥文件缺失时给出明确错误 |

### 5.2 媒体源端点（FR-S）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-S01 | 创建、编辑、删除、列出媒体源端点 | M1 | 删除前检查是否被媒体库引用 |
| FR-S02 | 本地端点由一个基础目录定义；库根路径必须位于该目录之内 | M1 | 越界路径被拒绝（含 `..`、符号链接逃逸） |
| FR-S03 | OpenList 端点由 Base URL + 认证方式定义；支持 API Token 与用户名/密码登录取 Token | M1 | 提供“测试连接”，失败时显示 HTTP 状态与错误信息 |
| FR-S04 | 支持多个 OpenList 实例与多个本地端点 | M1 | 库可任选端点；端点可被多个库复用 |
| FR-S05 | 写入预检：在目标库根路径创建临时目录、上传临时文件、重命名、删除 | M1 | 返回“可写 / 只读”及原因；结果可手动刷新 |
| FR-S06 | 只读端点上的媒体库标记为只读媒体库 | M1 | UI 显示只读徽标；写操作入口禁用；服务端拒绝执行 |
| FR-S07 | 记录端点能力（可列出、可写、可上传、驱动类型） | M1 | 预检结果持久化，供执行计划校验 |

### 5.3 媒体库（FR-L）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-L01 | 创建、编辑、删除媒体库：名称、源端点、根路径、媒体类型 | M1 | 同一端点上禁止重叠根路径（默认阻止，可强制并警告） |
| FR-L02 | 库级排除规则：通配符、目录名、文件大小阈值、关键字 | M1 | 被排除项不进入索引；规则可预览命中结果 |
| FR-L03 | 库级元数据配置：默认元数据源、语言、回退链、NFO 写入与图片写入开关（图片含海报、背景图、季海报、单集缩略图四个子开关） | M1 | 剧集级可覆盖；关闭的产物不进入计划、不下载、不写入 |
| FR-L04 | 库级命名模板：原地重命名模板与整理归档模板 | M1 | 模板可编辑、校验、实时预览 |
| FR-L05 | 库级定时扫描配置（cron，默认关闭） | M4 | 配置保存后按计划触发；M1 仅预留配置结构 |
| FR-L06 | 库详情页展示统计：剧集数、单集数、未识别数、待审核数、只读状态 | M1 | 数据与索引一致 |
| FR-L07 | 库级执行并发设置（1–16，默认 4；OpenList 实际取 `min(值, 4)`） | M1 | 同一计划并发 1 与并发 N 结果一致（顺序除外）；失败与取消语义不变 |
| FR-L08 | 库级 NFO / 图片写入开关；关闭的产物不进入计划、不下载、不写入 | M1 | 与计划生成联动；旧计划不受后续开关变更影响 |

### 5.4 扫描（FR-SC）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-SC01 | 支持全库扫描与选择子目录扫描 | M1 | 两种入口均生成后台任务并显示进度 |
| FR-SC02 | 支持增量扫描与强制全量扫描 | M1 | 增量仅处理新增或 `size`/`mtime` 变化的文件 |
| FR-SC03 | 视频扩展名可配置，默认 `mkv/mp4/avi/ts/m2ts/wmv/mov/flv/webm` | M1 | 非视频文件不进入索引 |
| FR-SC04 | 默认排除小于 50 MB 的文件、含 `sample/trailer/预告` 的文件、隐藏文件与隐藏目录 | M1 | 阈值与关键字可配置 |
| FR-SC05 | 不跟随指向库根之外的符号链接 | M1 | 越界符号链接不被扫描 |
| FR-SC06 | 识别多集单元：`S01E01-E02`、`S01E01E02`、`第01-02集`、`01-02` | M1 | 区间两侧均为 2～3 位数字才视为区间；`01-4k` 不是区间 |
| FR-SC07 | 文件被外部改名后，增量扫描失效旧路径、新增新路径 | M1 | 若同目录存在本工具生成的 NFO，按 `uniqueid` 恢复匹配关系 |
| FR-SC08 | 扫描任务可取消、失败可重试；进程重启后中断任务标记为“已中断”并可续跑 | M1 | 任务状态与日志可查；不产生半写索引 |
| FR-SC09 | 扫描进度通过 SSE 推送，断线时前端回退轮询 | M1 | 进度包含已发现、已解析、已跳过、失败数量 |
| FR-SC10 | 清理已消失文件的索引，保留历史操作记录 | M1 | 清理可手动触发并先给出影响数量 |

### 5.5 解析（FR-P）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-P01 | 按第 6.2 节规则从文件名与目录名解析剧名、年份、季、集、多集区间 | M1 | 附录 A 用例全部通过 |
| FR-P02 | 无剧名的纯集号文件从父目录补全剧名；父目录为季目录时再向上一级取剧名 | M1 | `01.mp4` 位于 `Show/Season 01/` 时解析为 `Show` S01E01 |
| FR-P03 | 中文数字季集转换（第一季、第十二集） | M1 | 与阿拉伯数字结果一致 |
| FR-P04 | 剥离技术标记：分辨率、片源、编码、音频、字幕组、发布组 | M1 | 不进入剧名；仅在模板显式引用时保留 |
| FR-P05 | 无法确定剧名与季集的文件标记为未识别 | M1 | 未识别文件不参与批量执行；可在 UI 手动补全 |
| FR-P06 | 解析规则以 golden 用例集驱动，含用户提供的样本 | M1 | 用例覆盖中英文、动漫、多集、纯集号、异常输入 |
| FR-P07 | 动漫绝对集号与特别篇：`SP01`、`OVA 01`、`特别篇` 归入特别篇（第 0 季） | M2 | 与 Bangumi 条目分集正确对应 |

### 5.6 匹配（FR-M）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-M01 | 依据解析出的剧名、年份、媒体类型调用元数据源搜索并打分 | M1 | 返回候选列表、来源、ID、标题、年份、海报、置信度 |
| FR-M02 | 默认预选最高分候选，但必须经人工确认后才可进入执行 | M1 | 未确认的剧集不能生成可执行计划 |
| FR-M03 | 置信度阈值：≥ 0.85 自动预选；0.60～0.85 标记低置信度；< 0.60 标记未匹配 | M1 | 审核工作台可按状态筛选与批量操作 |
| FR-M04 | 手动搜索：输入关键词重新搜索 | M1 | 搜索语言、年份可调整 |
| FR-M05 | 手动指定 TMDB / Bangumi ID 并锁定匹配 | M1 | 锁定后重新扫描或自动匹配不覆盖人工选择 |
| FR-M06 | 一次选择可批量应用到该剧全部季与单集 | M1 | 多季剧集逐季确认或一次性应用 |
| FR-M07 | 库级“全自动”开关：跳过人工确认直接生成计划 | M1 | 默认关闭；开启需二次确认并记录审计日志 |
| FR-M08 | 元数据源回退链：动漫默认 Bangumi → TMDB，其他默认单源 | M2 | NFO 记录实际来源与 ID |
| FR-M09 | 匹配结果记录来源、ID、置信度、锁定状态与匹配时间 | M1 | 支持重新匹配与清除匹配 |

### 5.7 刮削（FR-SR）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-SR01 | 获取剧集、季、单集详情：标题、原名、简介、首播日期、状态、评分、类型、制片方、演职员 | M1 | 字段缺失时留空，不导致失败 |
| FR-SR02 | 下载海报、背景图、季海报、单集缩略图 | M1 | 图片可单独关闭；失败仅告警 |
| FR-SR03 | 元数据缓存：搜索结果 1 天、详情 7 天、图片元数据 30 天 | M1 | 可手动清空；重复扫描不重复请求 |
| FR-SR04 | 主语言优先、回退语言补齐空字段 | M1 | 例：`zh-CN` 简介为空时回退 `en-US` |
| FR-SR05 | 刮削结果按剧集聚合，供审核、计划与 NFO 生成复用 | M1 | 重新刮削可覆盖缓存但保留人工锁定 |
| FR-SR06 | Bangumi 无演职员时允许演职员字段为空 | M2 | NFO 仍为合法 XML |
| FR-SR07 | 电影元数据：TMDB 电影搜索与详情、导演/编剧、时长 | M3 | 生成 `movie.nfo` 与电影图片 |

### 5.8 执行计划（FR-PL）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-PL01 | 按库或按剧集生成执行计划；计划包含每条变更的源路径、目标路径、动作与关联刮削产物 | M1 | 计划不写文件；生成过程只读 |
| FR-PL02 | 两种模式：原地重命名（默认）与整理归档 | M1 | 同一计划只能选择一种模式 |
| FR-PL03 | 预览逐条展示 before / after；支持按状态、动作、剧集筛选 | M1 | 未识别与低置信度条目不进入计划 |
| FR-PL04 | 冲突策略：目标被不同文件占用时默认跳过并报告；可选“覆盖”需逐计划显式勾选 | M1 | 默认零覆盖；覆盖操作记录审计日志 |
| FR-PL05 | 执行前逐条重新校验路径、大小、修改时间；不匹配的条目跳过并说明原因 | M1 | 外部变更不会导致误写 |
| FR-PL06 | 计划确认后进入执行；执行可取消 | M1 | 确认与执行是两个明确的用户动作；取消在当前条目完成后生效，已执行部分可撤销 |
| FR-PL07 | 部分失败时继续执行剩余条目，计划标记为“部分成功” | M1 | 失败明细可导出；可只重跑失败步骤 |
| FR-PL08 | 撤销：任意已完成批次均可撤销，前提是当前状态与执行后一致 | M1 | 被外部修改的条目拒绝撤销并报告 |
| FR-PL09 | 撤销本身作为新批次记录，支持再次查看 | M1 | 操作历史不可篡改（仅追加） |
| FR-PL10 | 禁止跨媒体源端点移动 | M1 | 跨端点操作在计划阶段被拒绝 |
| FR-PL11 | 计划不设过期时间，靠执行前重新校验兜底 | M1 | 陈旧计划执行时给出跳过原因 |
| FR-PL12 | 冲突检测覆盖同名文件、大小写不敏感文件系统、Unicode 归一化差异 | M1 | 检出后默认跳过 |

### 5.9 写入（FR-W）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-W01 | 本地端点：目录创建、原子重命名、同库内移动 | M1 | 同一文件系统内使用原子操作；失败不改动原文件 |
| FR-W02 | OpenList：通过服务端 API 执行 mkdir / rename / move / upload / remove | M1 | 不下载视频文件；所有请求使用正确鉴权头 |
| FR-W03 | OpenList 上传采用“临时名上传 + 重命名到最终名”；目录列表滞后的夸克系驱动直接上传最终名 | M1 | 媒体服务器不会读到半写 NFO / 图片；见 ADR-0010 |
| FR-W04 | 写入 NFO：`tvshow.nfo`、分集 NFO、可选 `season.nfo`、M3 `movie.nfo` | M1 | 字段映射见 6.5；单块 NFO 为合法 XML，UTF-8；多集 NFO 遵循 Kodi 多块约定 |
| FR-W05 | 写入图片：`poster.jpg`、`fanart.jpg`、`seasonNN-poster.jpg`、`<视频名>-thumb.jpg` | M1 | 图片内容校验通过后才上传 |
| FR-W06 | 多集单元写入一个含多个 `<episodedetails>` 块的 NFO | M1 | 命名与块结构见 6.5 |
| FR-W07 | 已存在的 NFO / 图片默认不覆盖 | M1 | 与计划级覆盖开关联动 |
| FR-W08 | 执行顺序：建目录 → 移动/重命名视频 → 上传 NFO → 上传图片 | M1 | 每步独立记录，失败可重试 |
| FR-W09 | 失败清理：临时文件与本次新建的空目录尽力清理 | M1 | 清理失败仅告警，不掩盖主错误 |
| FR-W10 | 写入操作幂等；重复执行同一计划不产生重复文件或错误覆盖 | M1 | 重跑失败步骤可安全执行 |
| FR-W11 | 源与目标为同一文件时跳过视频变更，但仍按库级开关写入已启用的单集级产物 | M1 | 目标被不同文件占用、源与目标均不存在或源快照漂移时整体跳过；已存在产物遵循 FR-W07 |

### 5.10 任务与历史（FR-T）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-T01 | 任务中心列出扫描、匹配、刮削、执行、撤销任务 | M1 | 支持按类型、状态、媒体库筛选 |
| FR-T02 | 任务状态机：`pending → running → succeeded / partial / failed / canceled / interrupted` | M1 | 状态不可非法跃迁；中断任务可续跑 |
| FR-T03 | 任务详情展示耗时、参数摘要、进度、日志与错误 | M1 | 日志按任务 ID 归档 |
| FR-T04 | 任务可取消、可重试；重试生成新任务并关联原任务 | M1 | 取消后不再产生新的写操作 |
| FR-T05 | 操作历史展示计划、每条变更、执行结果与撤销入口 | M1 | 只追加，不可编辑 |

### 5.11 设置（FR-SET）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-SET01 | TMDB 配置：v3 API Key 或 v4 Bearer Token、API 基址、语言、图片尺寸 | M1 | “测试”按钮返回账户可用性与配额错误 |
| FR-SET02 | 全局 HTTP(S) 代理与 `no_proxy`；可按元数据源覆盖 | M1 | 代理设置对 TMDB / Bangumi 生效，不影响本地端点 |
| FR-SET03 | Bangumi 配置：Access Token（可选）、User-Agent（含联系信息） | M1 | UA 不合规时测试连接给出明确提示 |
| FR-SET04 | 命名模板管理：按媒体类型与模式编辑、校验、恢复默认 | M1 | 保存前用样例数据渲染预览 |
| FR-SET05 | 清理元数据缓存、图片缓存 | M1 | 清理前显示条目数与占用 |
| FR-SET06 | 鉴权开关、修改密码、会话失效 | M1 | 修改密码后其他会话失效 |
| FR-SET07 | 日志级别与日志保留策略 | M4 | 修改后无需重启（可配置为重启生效） |

### 5.12 页面（FR-UI）

| ID | 页面 | 内容 | 里程碑 |
| --- | --- | --- | --- |
| FR-UI01 | 初始化 / 登录 | 创建管理员、登录、错误提示 | M1 |
| FR-UI02 | 仪表盘 | 库统计、最近任务、失败与待审核概览 | M1 |
| FR-UI03 | 媒体源端点 | 列表、新增、编辑、测试连接、写入预检 | M1 |
| FR-UI04 | 媒体库 | 列表、详情、根路径、排除规则、元数据源、模板、统计 | M1 |
| FR-UI05 | 任务中心 | 任务列表、进度、日志、取消、重试 | M1 |
| FR-UI06 | 匹配审核工作台 | 按未识别/低置信度/未匹配/已匹配筛选；搜索、选源、锁定、批量应用 | M1 |
| FR-UI07 | 执行计划 | 生成、预览、筛选、确认、执行、取消 | M1 |
| FR-UI08 | 历史与撤销 | 计划列表、变更明细、撤销、结果报告 | M1 |
| FR-UI09 | 设置 | 元数据源、代理、模板、鉴权、缓存 | M1 |
| FR-UI10 | 响应式布局 | 桌面优先；手机可完成审核与确认 | M1 |
| FR-UI11 | 国际化 | 默认中文；所有文案走 i18n key；英文翻译 M4 完整化 | M1 基础 / M4 完整 |

### 5.13 运维（FR-O）

| ID | 需求 | 里程碑 | 验收要点 |
| --- | --- | --- | --- |
| FR-O01 | `GET /healthz` 返回进程、数据库、任务队列健康状态 | M1 | Docker healthcheck 使用该端点 |
| FR-O02 | 结构化日志，包含任务 ID、计划 ID、端点 ID；日志轮转 | M1 | 可按任务检索 |
| FR-O03 | SQLite 数据文件位于 `/data`，支持直接备份 | M1 | 文档说明备份与恢复步骤 |
| FR-O04 | Docker Compose 部署；前端静态资源由后端提供；支持 `PUID/PGID` | M1 | 本地挂载目录权限正确；容器可读写 `/data` |
| FR-O05 | 支持通过环境变量配置端口、数据目录、密钥、日志级别 | M1 | 配置项有文档与默认值 |

---

## 6. 详细规则

### 6.1 扫描规则

- 递归遍历库根路径；OpenList 每个目录的 `fs/list` 首次请求强制刷新，然后按页取完（`per_page=200`）。
- 目录与文件均需通过排除规则；隐藏目录（以 `.` 开头）默认跳过。
- 每个文件记录：端点、绝对路径、父目录、文件名、扩展名、大小、修改时间。
- 增量判定：`size` 或 `mtime` 变化，或索引中不存在。
- 目录级提示：父目录名匹配季目录模式时，作为季号来源；再上一级作为剧集名来源。
- 文件消失：增量扫描将对应索引标记为 `missing`，不删除历史关联；清理任务可彻底移除。
- 扫描阶段不做网络请求；解析在扫描过程中完成，匹配需单独触发。

### 6.2 解析规则

按以下优先级匹配，命中即停止（越靠前越可信）：

| 优先级 | 模式 | 示例 | 结果 |
| --- | --- | --- | --- |
| 1 | `SxxExx-Eyy` / `SxxExxEyy` | `S01E01-E02` | 季 1，集 1–2，多集单元 |
| 2 | `SxxExx` | `Breaking.Bad.S01E01.1080p.BluRay.x264.mkv` | 季 1，集 1；剧名 `Breaking Bad` |
| 3 | `NxNN` | `Show.1x03.mkv` | 季 1，集 3 |
| 4 | `第x季 第y集/y话` | `绝命毒师 第1季 第02集.mp4` | 季 1，集 2；剧名 `绝命毒师` |
| 5 | `第x季` + `EPy` / `第y集` 分散 | `Show 第二季 EP05.mkv` | 季 2，集 5 |
| 6 | 特别篇 | `S00E01`、`SP01`、`OVA 01`、`特别篇` | 季 0，特别篇集号 |
| 7 | 纯集号 + 目录提示 | `01.mp4`、`01-4k.mp4`、`01~4k.mp4` | 集 1；剧名来自父目录；`4k` 为技术标记 |
| 8 | 纯集号区间 | `01-02.mkv` | 集 1–2，多集单元 |
| 9 | 年份 + 剧名 | `Show.2023.mkv`（无集号） | 电影或无法确定季集，按媒体类型处理 |

补充规则：

- **中文数字**：`一`～`十`、`十一`～`九十九` 转换为阿拉伯数字；`第一季` → 1。
- **技术标记**：`2160p/4k/1080p/720p/480p`、`BluRay/WEB-DL/WEBRip/HDTV/DVDRip`、`x264/x265/H.264/HEVC/AV1`、`DDP/AAC/FLAC`、`[字幕组]`、`-GROUP` 从剧名中剥离，并可被模板变量引用。
- **区间判定**：区间两侧都必须是 2～3 位纯数字；`01-4k`、`01~4k` 中 `4k` 不是数字，故不构成区间，`4k` 作为画质标记。
- **归一化**：全角转半角、统一大小写（比较时）、去除多余标点与空白；匹配比较时忽略 `the/a/an` 等冠词差异（可配置）。
- **未识别条件**：无法得到剧名，或无法得到季集（且媒体类型为剧集/动漫）。
- **电影**：不要求季集；剧名 + 年份即可，集号固定为 1。
- **剧集目录推断**：若路径中存在季目录（`Season 01`、`S01`、`第一季`），其上一级为剧集目录；否则视频所在目录为剧集目录。用于写入 `tvshow.nfo` 与海报。

实现约束：主解析器使用 **guessit 4.5.x**；本节与附录 A 是验收行为，包装层负责前置归一化（中文区间、`SP/OVA/特别篇`、全角括号）与后处理（目录补全、release group 与字幕语言纠错）。guessit 的版本与已知差异见后端设计文档。

### 6.3 匹配与置信度

候选来源：

- 电视剧 / 电影：TMDB `search/tv`、`search/movie`。
- 动漫：Bangumi `POST /v0/search/subjects`（`filter.type=[2]`），可回退 TMDB。

评分维度（0–1）：

| 维度 | 权重 | 说明 |
| --- | --- | --- |
| 标题相似度 | 0.55 | 归一化后的编辑距离 / 包含关系；同时比较 `name`、`name_cn`、`original_name`、别名 |
| 年份 | 0.20 | 完全一致 1.0；±1 年 0.7；缺失 0.4；相差更大 0 |
| 分集覆盖 | 0.15 | 解析出的季/集在候选条目中存在则加分 |
| 类型与来源 | 0.10 | 媒体类型、原始语言、条目热度/评分 |

阈值：

- `≥ 0.85`：自动预选，仍需人工确认（除非开启库级全自动）。
- `0.60 ～ 0.85`：低置信度，默认列入待审核。
- `< 0.60`：未匹配，进入待审核的“未匹配”分组。
- 人工选择或输入 ID 后，置信度记为 1.0 并锁定。

### 6.4 命名模板

变量：

| 变量 | 含义 | 示例 |
| --- | --- | --- |
| `{title}` | 库语言下的剧名 / 电影名 | `绝命毒师` |
| `{original_title}` | 原始标题 | `Breaking Bad` |
| `{year}` | 首播年份 | `2008` |
| `{season:02}` | 季号，补零 | `01` |
| `{episode:02}` | 集号，补零 | `01` |
| `{episode_end:02}` | 多集结束集号 | `02` |
| `{episode_title}` | 单集标题 | `Pilot` |
| `{quality}` | 分辨率 / 画质标记 | `1080p` |
| `{source}` | 片源 | `BluRay` |
| `{group}` | 字幕组 / 发布组 | `SubsPlease` |
| `{ext}` | 扩展名（含点） | `.mkv` |

规则：

- 空变量与其相邻的分隔符自动折叠，避免出现 ` - - `、`()` 等残留。
- 非法字符 `/\:*?"<>|` 替换为空格；去除首尾空格与点；按字节限制长度（默认 255）。
- 目录名与文件名使用同一套清洗规则。
- 默认模板：

| 场景 | 默认模板 |
| --- | --- |
| 原地重命名（剧集） | `{title} - S{season:02}E{episode:02} - {episode_title}{ext}` |
| 原地重命名（多集） | `{title} - S{season:02}E{episode:02}-E{episode_end:02} - {episode_title}{ext}` |
| 整理归档（剧集） | `{title} ({year})/Season {season:02}/{title} - S{season:02}E{episode:02} - {episode_title}{ext}` |
| 整理归档（多集） | `{title} ({year})/Season {season:02}/{title} - S{season:02}E{episode:02}-E{episode_end:02} - {episode_title}{ext}` |
| 电影（原地） | `{title} ({year}){ext}` |
| 电影（归档） | `{title} ({year})/{title} ({year}){ext}` |

- 年份缺失时省略 `({year})`；单集标题缺失时省略 ` - {episode_title}`。
- 默认模板**不保留**分辨率 / 片源 / 字幕组标记；需要时由用户在模板中显式加入。
- 模板保存前，用库内样例数据渲染并展示预览；非法模板拒绝保存。

### 6.5 NFO 与图片

文件命名与位置：

| 产物 | 位置 | 命名 |
| --- | --- | --- |
| 剧集 NFO | 剧集目录 | `tvshow.nfo` |
| 分集 NFO | 视频同目录 | `<视频文件名（不含扩展名）>.nfo` |
| 季 NFO（可选） | 季目录 | `season.nfo` |
| 剧集海报 | 剧集目录 | `poster.jpg` |
| 剧集背景 | 剧集目录 | `fanart.jpg` |
| 季海报 | 季目录 | `seasonNN-poster.jpg` |
| 单集缩略图 | 视频同目录 | `<视频文件名（不含扩展名）>-thumb.jpg` |
| 电影 NFO（M3） | 电影目录 | `movie.nfo` 或 `<视频文件名>.nfo` |

`tvshow.nfo` 字段映射：

| NFO 字段 | TMDB | Bangumi | 说明 |
| --- | --- | --- | --- |
| `title` | `name`（按语言） | `name_cn`（`zh-CN`）否则 `name` | 库语言优先 |
| `originaltitle` | `original_name` | `name` | |
| `sorttitle` | `name` 归一化 | 同左 | 去除冠词与标点 |
| `plot` / `outline` | `overview` | `summary` | 回退语言补齐；去除多余换行 |
| `year` | `first_air_date` 前 4 位 | `date` 前 4 位 | 缺失留空 |
| `premiered` | `first_air_date` | `date` | `YYYY-MM-DD` |
| `status` | `status` | — | |
| `genre` | `genres[].name` | `tags`（可选筛选） | 多个 `<genre>` |
| `studio` | `networks[].name` / `production_companies` | `meta_tags`（可选） | 多个 `<studio>` |
| `rating` | `vote_average` | `rating.score` | 0–10 |
| `votes` | `vote_count` | `rating.total` | |
| `uniqueid` | `type="tmdb"` | `type="bangumi"` | 当前库来源默认 `default="true"` |
| `actor` | `aggregate_credits.cast` 前 N 位 | 可空 | `<name> <role> <order> <thumb>` |
| `thumb` | `poster.jpg` | `poster.jpg` | 本地相对路径 |
| `fanart` | `fanart.jpg` | `fanart.jpg` | 无背景图时省略 |
| `season` / `episode` | 统计值 | 统计值 | 总季数 / 总集数 |

分集 NFO 字段：`title`、`showtitle`、`season`、`episode`、`plot`、`aired`、`runtime`、`rating`、`uniqueid`（所属剧 ID）。多集单元在同一个 NFO 中写入多个 `<episodedetails>` 块，每块对应一集。

图片规则：

- 来源：TMDB 按用途选择尺寸（poster `w500`、backdrop `w1280`、still `w300`）；Bangumi 使用 `images.large`。
- 下载后校验 MIME 与文件头，限制单文件大小（默认 20 MB）；失败跳过并记录。
- 已有同名图片默认不覆盖；与计划级覆盖开关联动。
- 图片下载失败不使整条计划失败，仅标记该产物缺失。

兼容性说明：

- Jellyfin、Emby、Kodi 原生读取 NFO 与上述图片命名。
- **Plex 原生不读取 NFO**，依赖目录结构与文件名；本工具保证其命名兼容，NFO 仅供第三方 Plex 代理使用。
- 多集 NFO 的多块写法在 Kodi 中受支持；该文件不是严格单根 XML，而是 Kodi 约定的多个同级 `<episodedetails>` 块。Jellyfin / Emby 可能只识别第一集，需在真实服务器上验证并记录为已知限制。

### 6.6 冲突、失败与撤销

- **冲突**：目标路径被不同文件占用（含大小写不敏感、Unicode 归一化后同名）时，默认跳过并记录；计划级“覆盖”需显式勾选。
- **同文件**：源与目标为同一文件（NFC 归一化后完整路径相等）时，跳过视频变更，仍按开关写入已启用的单集级产物。
- **校验**：执行前检查源路径存在、`size`/`mtime` 与索引一致、目标父目录可写。任一不满足则跳过该条。
- **部分失败**：单条失败不阻断后续条目；计划状态为 `partial`，失败条目可单独重试。
- **写入顺序**：建目录 → 移动/重命名视频 → 上传 NFO → 上传图片。每步写入操作日志。
- **撤销**：
  - 仅允许撤销状态为 `completed` 或 `partial` 的计划。
  - 逐条校验当前状态与执行后一致（本地比较路径、大小、修改时间；OpenList 比较路径、大小、修改时间）。
  - 反向执行：删除本工具新建的 NFO / 图片 / 目录，恢复重命名与移动。
  - 被外部修改的条目拒绝撤销并报告；其余条目继续撤销。
  - 撤销作为新计划记录，可再次撤销（即重做）需重新人工确认。
- **创建文件清单**：操作日志必须区分“本工具新建”与“已存在未改动”，撤销只删除前者。

### 6.7 OpenList 写入约束

- 鉴权：`Authorization: <JWT>`，**不带** `Bearer` 前缀。
- 目录列表：`POST /api/fs/list`，字段 `path`、`page`、`per_page`（默认 200），响应用 `{code,message,data}`，成功 `code=200`。
- 文件信息：`POST /api/fs/get`；`raw_url` 为短期签名地址，不持久化。
- 变更：`POST /api/fs/mkdir`、`/rename`、`/move`、`/remove`。
- 上传：`PUT /api/fs/put`，`File-Path` 头为 URL 编码后的完整目标路径；显式设置 `Overwrite: false`（覆盖模式除外）；流式上传并使用长超时。
- 权限：上传与创建目录需要 `write` + `write_content`；重命名/移动/删除需要 `write`。权限不足时展示驱动返回的原因。
- 只读驱动：STRM 驱动只读，部分驱动标记 `NoUpload`；写入预检必须识别并禁用写入口。
- 分页：单页最多 500，默认使用 200；遍历时按 `total` 循环取页。
- 所有路径以 `/` 开头，执行前做规范化与 URL 编码；禁止 `..` 穿越。

### 6.8 只读媒体库

- 只读判定：写入预检失败、驱动只读、权限不足。
- 允许：扫描、解析、匹配、刮削到缓存、生成计划、预览。
- 禁止：执行写入/重命名/撤销。
- UI：库卡片与详情页显示只读徽标及原因；执行按钮禁用并附说明；API 返回 403 业务错误码。

---

## 7. 非功能需求

| ID | 类别 | 需求 |
| --- | --- | --- |
| NFR-01 | 性能 | 单库 5 万文件：本地全量扫描 ≤ 3 分钟（4 核基准；2 核约 3.5 分钟）；OpenList 全量扫描 ≤ 15 分钟（网络正常、限速内）。扫描过程内存占用与文件数线性、可流式处理。 |
| NFR-02 | 性能 | 扫描并发：本地可配（默认 4）；OpenList 每实例并发 4；TMDB 默认 8 req/s、并发 4；Bangumi 1 req/s。所有外部请求支持 429/5xx 指数退避。 |
| NFR-03 | 可靠性 | 写入失败不产生半写文件；OpenList 使用临时名 + 重命名；本地使用原子重命名。任务中断后可安全重跑。 |
| NFR-04 | 数据安全 | 默认零覆盖；撤销只删除本工具新建的文件；操作日志只追加。 |
| NFR-05 | 安全 | 库根路径与所有操作路径必须限制在端点/库根之内，拒绝 `..`、绝对路径逃逸与越界符号链接。 |
| NFR-06 | 安全 | 凭据 AES-GCM 加密；密钥文件 0600；UI 与 API 不回显明文；导出配置剔除密钥。 |
| NFR-07 | 安全 | 登录限速、CSRF 校验、HttpOnly/SameSite Cookie；所有外部文本写入 NFO 前做 XML 转义；前端默认转义。 |
| NFR-08 | 安全 | 端点 URL 仅允许 `http` / `https`；限制响应体大小；图片仅从已配置的元数据源基址下载，不把用户输入当作下载地址（防 SSRF）；外部图片校验 MIME 与文件头。 |
| NFR-09 | 兼容性 | 目标媒体服务器：Jellyfin、Emby（NFO + 图片）、Kodi（NFO）；Plex 仅保证命名与目录结构。 |
| NFR-10 | 兼容性 | OpenList 以当前 API 为准；对 AList 兼容性尽力而为，不对旧版行为做保证。 |
| NFR-11 | 可观测性 | 结构化日志、任务 ID 贯穿、`/healthz`、错误信息包含端点/路径/提供方与可操作建议。 |
| NFR-12 | 可维护性 | 后端 Python 3.14、FastAPI、同步 SQLAlchemy、SQLite ≥ 3.51.3（WAL，镜像固定 3.54.0）、guessit 4.5.x；前端 Vue 3 + TypeScript + Vite；前后端类型由 OpenAPI 生成。 |
| NFR-13 | 可维护性 | 解析器、模板渲染、NFO 生成、OpenList 客户端均为独立模块，具备单元测试。 |
| NFR-14 | 国际化 | 前端文案走 i18n key；默认 `zh-CN`；日期、数字按 locale 展示；NFO 语言按库配置。 |
| NFR-15 | 可访问性 | 表单具备 label、键盘可操作、颜色对比度符合 WCAG AA 基础要求。 |
| NFR-16 | 部署 | 单容器运行；数据卷 `/data`；媒体目录按需挂载；支持 `PUID/PGID`；healthcheck 使用 `/healthz`。 |
| NFR-17 | 规模 | 任务与索引分页查询；列表接口默认每页 50，最大 200；SSE 进度事件节流（≥ 500 ms）。 |
| NFR-18 | 许可证 | 分发镜像附带 guessit（LGPL-3.0-or-later）许可证文本与源码获取说明；不修改库源码。 |

---

## 8. 数据模型

SQLite 为唯一事实来源；NFO 只是刮削产物。本节是概念级数据模型；字段级 DDL、索引、约束与路径键规则以 [`docs/backend-design.md`](./backend-design.md) 与 [`docs/db/schema.sql`](./db/schema.sql) 为准。

| 表 | 关键字段 | 说明 |
| --- | --- | --- |
| `users` | `id`, `username`, `password_hash`, `created_at` | 单管理员；预留多用户 |
| `sessions` | `id`, `user_id`, `csrf_token`, `expires_at`, `created_at` | 会话与 CSRF |
| `source_endpoints` | `id`, `name`, `type`, `base_url`, `base_path`, `credentials_enc`, `capabilities_json`, `last_checked_at` | 本地 / OpenList |
| `libraries` | `id`, `name`, `endpoint_id`, `root_path`, `media_type`, `default_provider`, `provider_fallback_json`, `language`, `exclusions_json`, `templates_json`, `scan_schedule`, `writable`, `created_at`, `updated_at` | 唯一约束：`(endpoint_id, root_path)` |
| `series` | `id`, `library_id`, `folder_path`, `parsed_title`, `year`, `provider`, `subject_id`, `confidence`, `match_locked`, `match_state`, `metadata_json`, `created_at`, `updated_at` | 剧集级元数据可存 JSON 快照 |
| `seasons` | `id`, `series_id`, `season_number`, `provider_season_id`, `name`, `poster_url`, `episode_count` | 唯一约束：`(series_id, season_number)` |
| `episodes` | `id`, `series_id`, `season_id`, `season_number`, `episode_number`, `provider_episode_id`, `title`, `overview`, `air_date`, `runtime`, `still_url`, `rating` | 唯一约束：`(series_id, season_number, episode_number)` |
| `media_files` | `id`, `library_id`, `endpoint_id`, `series_id`, `path`, `parent_path`, `name`, `ext`, `size`, `mtime`, `season_number`, `episode_start`, `episode_end`, `parse_state`, `index_state`, `last_scan_id`, `created_at`, `updated_at` | 唯一约束：`(endpoint_id, path)` |
| `tasks` | `id`, `type`, `library_id`, `status`, `progress`, `params_json`, `result_json`, `error`, `started_at`, `finished_at`, `created_at` | 任务状态机 |
| `plans` | `id`, `library_id`, `mode`, `status`, `summary_json`, `created_at`, `confirmed_at`, `executed_at`, `undone_at` | 执行计划 |
| `plan_items` | `id`, `plan_id`, `media_file_id`, `action`, `src_path`, `dst_path`, `sidecars_json`, `status`, `error` | 逐条变更 |
| `operations` | `id`, `plan_id`, `plan_item_id`, `endpoint_id`, `op_type`, `src_path`, `dst_path`, `size`, `mtime`, `created_object`, `status`, `created_at` | 撤销依据；只追加 |
| `provider_cache` | `provider`, `cache_key`, `language`, `payload_json`, `fetched_at`, `expires_at` | 主键：`(provider, cache_key, language)` |
| `settings` | `key`, `value_json`, `encrypted`, `updated_at` | 系统设置 |

约束与索引：

- `media_files(endpoint_id, path)` 唯一；`series(library_id, folder_path)` 唯一。
- 常用查询索引：`media_files(library_id, parse_state)`、`series(library_id, match_state)`、`tasks(status, created_at)`、`plans(library_id, created_at)`。
- 删除媒体库前要求先清理或迁移索引；删除端点前检查库引用。
- SQLite 启用 WAL、外键、`busy_timeout`。

---

## 9. API 设计

### 9.1 统一约定

- 前缀：`/api/v1`。
- 成功响应：`{"code": 0, "data": <object>}`。
- 错误响应：`{"code": <非 0 整数>, "message": "<可读信息>", "detail": <object|string|null>}`。
- 列表分页：`data` 为 `{"items": [...], "total": <int>, "page": <int>, "page_size": <int>}`。
- HTTP 状态码表达类别（400/401/403/404/409/422/429/500），`code` 表达稳定业务错误。
- 所有时间使用 ISO 8601（UTC），路径使用端点内的绝对路径（以 `/` 开头）。
- 写操作需 `X-CSRF-Token` 头（关闭鉴权时除外）。

示例：

```json
{"code": 0, "data": {"items": [], "total": 0, "page": 1, "page_size": 50}}
```

```json
{"code": 40401, "message": "媒体库不存在", "detail": {"library_id": 12}}
```

### 9.2 端点清单

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/setup` | 首次初始化管理员 |
| POST | `/api/v1/auth/login` | 登录 |
| POST | `/api/v1/auth/logout` | 登出 |
| GET | `/api/v1/auth/me` | 当前用户与 CSRF Token |
| GET / POST | `/api/v1/sources` | 端点列表 / 新建 |
| GET / PATCH / DELETE | `/api/v1/sources/{id}` | 端点详情 / 更新 / 删除 |
| POST | `/api/v1/sources/{id}/test` | 测试连接 |
| POST | `/api/v1/sources/{id}/preflight` | 写入预检 |
| GET / POST | `/api/v1/libraries` | 库列表 / 新建 |
| GET / PATCH / DELETE | `/api/v1/libraries/{id}` | 库详情 / 更新 / 删除 |
| POST | `/api/v1/libraries/{id}/scan` | 触发扫描（body：`path?`, `full?`） |
| GET | `/api/v1/libraries/{id}/series` | 剧集列表（筛选、分页） |
| POST | `/api/v1/libraries/{id}/plans` | 生成执行计划 |
| GET | `/api/v1/series/{id}` | 剧集详情（含季、集、匹配） |
| GET | `/api/v1/series/{id}/candidates` | 搜索候选（`query`, `provider?`, `year?`） |
| PATCH | `/api/v1/series/{id}/match` | 手动匹配 / 锁定 / 清除 |
| POST | `/api/v1/series/{id}/scrape` | 执行刮削 |
| POST | `/api/v1/series/{id}/plans` | 按剧集生成计划 |
| GET | `/api/v1/media-files` | 媒体文件列表（库、状态、分页） |
| PATCH | `/api/v1/media-files/{id}` | 手动补全解析结果 |
| GET | `/api/v1/plans` | 计划列表 |
| GET | `/api/v1/plans/{id}` | 计划详情与逐条变更 |
| POST | `/api/v1/plans/{id}/confirm` | 确认计划 |
| POST | `/api/v1/plans/{id}/execute` | 执行计划（生成任务） |
| POST | `/api/v1/plans/{id}/undo` | 撤销计划 |
| POST | `/api/v1/plans/{id}/retry-failed` | 重跑失败条目 |
| GET | `/api/v1/tasks` | 任务列表 |
| GET | `/api/v1/tasks/{id}` | 任务详情与日志 |
| POST | `/api/v1/tasks/{id}/cancel` | 取消任务 |
| POST | `/api/v1/tasks/{id}/retry` | 重试任务 |
| GET | `/api/v1/events` | SSE 事件流 |
| GET | `/api/v1/providers` | 元数据源状态 |
| POST | `/api/v1/providers/{key}/test` | 测试元数据源 |
| GET / PATCH | `/api/v1/settings` | 读取 / 更新设置 |
| POST | `/api/v1/cache/clear` | 清理缓存 |
| GET | `/healthz` | 健康检查（不在 `/api/v1` 下） |
| GET | `/api/docs`, `/openapi.json` | OpenAPI 文档 |

### 9.3 SSE 事件

`GET /api/v1/events`（Cookie 鉴权）推送：

| 事件 | 载荷 |
| --- | --- |
| `task.progress` | `task_id`, `type`, `status`, `progress`, `counts`, `message` |
| `task.finished` | `task_id`, `status`, `summary` |
| `plan.progress` | `plan_id`, `status`, `done`, `total`, `failed` |
| `plan.finished` | `plan_id`, `status`, `summary` |
| `heartbeat` | 时间戳，每 15 秒 |

前端断线后自动重连并使用 `Last-Event-ID` 补齐；同时保留轮询接口作为回退。

### 9.4 OpenAPI 与前端联调

- `/api/docs` 展示 Swagger UI，`/openapi.json` 为机器可读规范。
- **每个接口必须声明响应模型**，包括统一包络、分页结构、错误结构与字段说明；不允许出现无 schema 的 `object`。
- 关键接口提供请求 / 响应示例（成功、校验失败、权限不足、只读库、冲突）。
- 枚举字段（任务状态、计划状态、媒体类型、匹配状态）在 OpenAPI 中声明为 enum。
- CI 中使用 OpenAPI 生成前端 TypeScript 类型与请求客户端，前后端类型不一致时构建失败。

### 9.5 业务错误码

| code | HTTP | 含义 |
| --- | --- | --- |
| 0 | 200 | 成功 |
| 40001 | 400 | 参数校验失败 |
| 40101 | 401 | 未登录或会话失效 |
| 40301 | 403 | 无权限 / 只读媒体库 |
| 40401 | 404 | 资源不存在 |
| 40901 | 409 | 状态冲突 / 目标已存在 |
| 40902 | 409 | 库根路径重叠 |
| 42201 | 422 | 外部元数据源错误 |
| 42901 | 429 | 触发限速 |
| 50001 | 500 | 内部错误 |
| 50002 | 502 | 媒体源端点不可达或写入失败 |

---

## 10. 页面清单

| 路由 | 页面 | 关键交互 |
| --- | --- | --- |
| `/setup` | 初始化 | 创建管理员、密钥提示 |
| `/login` | 登录 | 登录、错误与限速提示 |
| `/` | 仪表盘 | 统计卡片、最近任务、待审核入口 |
| `/sources` | 媒体源端点 | 新增 / 编辑 / 测试连接 / 写入预检 |
| `/libraries` | 媒体库列表 | 新建 / 删除 / 统计 / 只读徽标 |
| `/libraries/:id` | 媒体库详情 | 配置、扫描、排除规则、模板、剧集列表 |
| `/review/:libraryId` | 匹配审核工作台 | 筛选、搜索、选源、锁定、批量应用、生成计划 |
| `/plans` | 执行计划与历史 | 计划列表、状态、撤销入口 |
| `/plans/:id` | 计划详情 | before/after、筛选、确认、执行、失败重试 |
| `/tasks` | 任务中心 | 进度、日志、取消、重试 |
| `/settings` | 设置 | 元数据源、代理、UA、模板、鉴权、缓存 |

交互要求：

- 所有破坏性操作需二次确认，并展示影响条目数。
- 只读库的写操作按钮禁用，悬停/点击显示原因。
- 长任务有全局进度指示，不阻塞其他页面操作。
- 移动端可完成审核与确认，不要求完整管理能力。

---

## 11. 外部集成约束

### 11.1 TMDB

- 基址：`https://api.themoviedb.org/3`，可配置代理与基址。
- 鉴权：v3 `api_key` 查询参数，或 v4 Read Access Token 的 Bearer 头；两者择一。
- 使用接口：
  - `GET /configuration`：图片基址与尺寸。
  - `GET /search/tv`、`GET /search/movie`：`query`、`language`、`first_air_date_year`、`include_adult=false`。
  - `GET /tv/{id}?append_to_response=external_ids,alternative_titles`。
  - `GET /tv/{id}/season/{n}`（包含分集列表）。
  - `GET /tv/{id}/aggregate_credits`（演职员）。
  - `GET /movie/{id}`、`GET /movie/{id}/credits`（M3）。
- 图片：`https://image.tmdb.org/t/p/{size}{path}`；poster `w500`、backdrop `w1280`、still `w300`，可配置。
- 语言：`zh-CN` 优先，空字段回退 `en-US`；`language` 不保证有翻译。
- 限制：官方量级约 40 req/s；本工具默认 8 req/s、并发 4，429 指数退避。
- 空值：`poster_path`、`backdrop_path`、`still_path`、`runtime`、`air_date` 可能为 `null`，必须显式处理。

### 11.2 Bangumi

- 基址：`https://api.bgm.tv/v0`。
- User-Agent：必须为描述性 UA，包含应用名、版本与联系信息；裸默认 UA 会返回 403。设置页提供配置项。
- 鉴权：公共元数据无需 token；可选 Access Token（Bearer），用于提高限额或访问受限数据。
- 使用接口：
  - `POST /search/subjects?limit=&offset=`，body 含 `keyword`、`sort="match"`、`filter":{"type":[2]}`。
  - `GET /subjects/{id}`。
  - `GET /episodes?subject_id=&type=0&limit=200&offset=`（`type=0` 本篇，`1` 特别篇）。
- 字段：`name` 为原名（多为日文），`name_cn` 为中文名；`summary` 含 CRLF；`date` 可能为空或不完整；图片为绝对 URL。
- 限制：未公布明确速率，本工具默认 1 req/s，403/429 指数退避并缓存。
- 动漫映射：一个 Bangumi 条目视为一个剧集（通常对应一季）；分集按 `sort` / `ep` 排序；特别篇对应 `type=1`。

### 11.3 OpenList

- 鉴权：`POST /api/auth/login` 获取 JWT；后续请求头 `Authorization: <JWT>`（不带 `Bearer`）。
- 响应包络：`{"code", "message", "data"}`，成功 `code=200`。
- 目录列表：`POST /api/fs/list`，`path`、`page`、`per_page`（默认 200，最大 500）。
- 文件信息：`POST /api/fs/get`。
- 变更：`mkdir`、`rename`、`move`、`remove`。
- 上传：`PUT /api/fs/put`，`File-Path` 头为 URL 编码的完整路径；`Overwrite` 头控制覆盖；长超时、流式。
- 权限：上传与建目录需 `write` + `write_content`；重命名/移动/删除需 `write`；部分驱动 `NoUpload`；STRM 驱动只读。
- 缓存：目录列表按路径 + `mtime` 缓存；`raw_url` 短期有效，不持久化。
- 版本：以当前 OpenList API 为准；AList 兼容性尽力而为。

---

## 12. 里程碑与验收

### M1：电视剧 + 本地 + OpenList

范围：FR-A、FR-S、FR-L（不含 L05）、FR-SC、FR-P、FR-M（不含 M08）、FR-SR（不含 SR07）、FR-PL、FR-W、FR-T、FR-SET、FR-UI、FR-O。

验收标准：

1. 给定附录 A 的解析语料，解析结果 100% 符合预期；未识别文件不进入任何执行计划。
2. 本地与 OpenList 均可完成“扫描 → 匹配 → 刮削 → 生成计划 → 执行 → 撤销”全流程。
3. 生成的目录与文件名可被 Jellyfin、Emby、Plex 正确识别；NFO 与图片可被 Jellyfin、Emby 读取（需真实服务器实测并留档）。
4. 冲突场景零覆盖、零丢失；所有跳过与失败均有可读原因。
5. 撤销后本地文件树与执行前哈希一致；OpenList 按路径、大小、修改时间核验一致。
6. 模拟网络中断、429、OpenList 5xx、只读驱动时，不产生半写文件，任务可恢复。
7. 只读媒体库扫描、匹配、预览正常，所有写入口被禁用且 API 拒绝执行。
8. 单库 5 万文件规模下扫描与计划生成可完成，SSE 进度正常。
9. `/api/docs` 中所有接口均有响应模型、字段说明与示例；前端可据此生成类型并通过联调。
10. `docker compose up` 后完成初始化、添加源、建库、扫描、执行的最小闭环；`/healthz` 正常。

### M2：动漫 + Bangumi

- 动漫库、Bangumi 搜索 / 详情 / 分集、绝对集号与特别篇映射。
- 动漫默认回退链 `Bangumi → TMDB`。
- 验收：至少 20 部不同命名风格的动漫样本匹配正确；特别篇进入第 0 季。

### M3：电影

- 电影库、TMDB 电影搜索与详情、`movie.nfo`、电影图片、电影命名模板。
- 验收：电影目录可被 Jellyfin / Emby / Plex 正确识别。

### M4：增强

- 定时扫描（cron）、外挂字幕跟随重命名、完整英文 i18n、日志级别在线调整、通知（可选）。
- 验收：cron 按计划触发；字幕与视频同名重命名且可撤销。

---

## 13. 测试策略

| 层级 | 内容 |
| --- | --- |
| 单元测试 | 解析器 golden 用例（附录 A + 用户样本）、中文数字转换、模板渲染与清洗、NFO 生成、评分函数 |
| 契约测试 | TMDB / Bangumi 响应夹具；OpenList 请求与响应夹具；错误码与重试 |
| 集成测试 | 临时目录上的完整流程；SQLite 迁移；任务状态机；计划 / 撤销 |
| 故障注入 | 429、超时、断连、只读驱动、上传部分失败、磁盘只读 |
| 兼容性测试 | Jellyfin、Emby 实际扫描生成结果；Kodi NFO 解析；Plex 命名识别；多集 NFO 行为记录 |
| E2E | Docker 启动 → 初始化 → 添加源 → 建库 → 扫描 → 审核 → 执行 → 撤销 |
| 性能测试 | 5 万文件索引、分页查询、SSE 进度、内存占用 |
| 前端 | 关键交互（审核、确认、撤销）的组件测试与可访问性检查 |

---

## 14. 风险与开放问题

| 风险 | 影响 | 应对 |
| --- | --- | --- |
| 多集 NFO 多块写法在 Jellyfin / Emby 中可能只识别第一集 | 元数据不完整 | 真实服务器实测；记录限制；必要时提供“只写第一集”库级开关 |
| Plex 原生不读取 NFO | 用户误以为 Plex 会显示简介 | 文档与 UI 明确说明；仅保证命名兼容 |
| OpenList 驱动能力差异（STRM 只读、NoUpload、权限位） | 写入失败 | 写入预检；只读库；错误信息展示驱动原因 |
| Bangumi 未公布速率且要求自定义 UA | 403 / 429 | 默认 1 req/s、强制 UA 配置、缓存、退避 |
| TMDB 在部分网络不可达 | 无法刮削 | 代理与自定义基址；连接测试 |
| 文件名启发式误判 | 错误重命名 | 默认人工确认；置信度与审核工作台；锁定；撤销 |
| 大小写不敏感 / Unicode 归一化导致同名冲突 | 覆盖风险 | 冲突检测按大小写与 NFC 归一化比较；默认跳过 |
| OpenList `raw_url` 过期 | 图片 / 下载失效 | 不持久化签名 URL；只存路径，按需重新获取 |
| 大库扫描内存与 API 压力 | 任务失败或限速 | 流式分页、并发上限、缓存、断点续跑 |
| 密钥丢失 | 凭据不可解密 | 初始化时提示备份 `APP_SECRET` / `secret.key` |

开放问题（实现前需确认）：

1. Bangumi User-Agent 中的联系信息由部署者填写，默认值需在文档中给出模板。
2. 多集 NFO 在目标媒体服务器上的实际表现需实测后回填本文档。
3. 动漫多季在 Bangumi 中可能是独立条目，跨季目录的匹配策略需在 M2 用真实样本验证。
4. 电影是否需要独立的审核状态与模板（M3 细化）。

---

## 15. 附录

### A. 解析用例

| 输入 | 所在目录 | 期望结果 |
| --- | --- | --- |
| `Breaking.Bad.S01E01.1080p.BluRay.x264.mkv` | `/tv/Breaking Bad/` | 剧名 `Breaking Bad`，S01E01，技术标记：1080p/BluRay/x264 |
| `绝命毒师 第1季 第02集.mp4` | `/tv/绝命毒师/` | 剧名 `绝命毒师`，S01E02 |
| `s01e03.pilot.hdtv.mkv` | `/tv/Show/` | 剧名 `Show`（目录补全），S01E03，标记 HDTV |
| `01.mp4` | `/tv/Show/Season 01/` | 剧名 `Show`，S01E01 |
| `01-4k.mp4` | `/tv/Show/Season 01/` | 剧名 `Show`，S01E01，`4k` 为画质标记，不是区间 |
| `01~4k.mp4` | `/tv/Show/Season 01/` | 同上 |
| `Show.S02E05-E06.720p.WEB-DL.mkv` | `/tv/Show/` | S02E05–E06，多集单元 |
| `Show.1x03.mkv` | `/tv/Show/` | S01E03 |
| `[SubsPlease] Anime - 07 [1080p].mkv` | `/anime/Anime/` | 剧名 `Anime`，绝对集号 7，字幕组 `SubsPlease` |
| `Anime 第二季 第十二集.mkv` | `/anime/Anime/` | S02E12，中文数字转换 |
| `Show.S00E01.Special.mkv` | `/tv/Show/` | 特别篇，S00E01 |
| `Show.OVA.01.mkv` | `/anime/Show/` | 特别篇 S00E01（M2） |
| `Show.2023.1080p.mkv` | `/movies/` | 电影 `Show`，2023 |
| `random_video.mp4` | `/downloads/` | 未识别 |

### B. 命名样例

输入：`Breaking.Bad.S01E01.1080p.BluRay.x264.mkv`（TMDB：`Breaking Bad`，2008，单集标题 `Pilot`，库语言 `zh-CN`）

- 原地重命名：`绝命毒师 - S01E01 - Pilot.mkv`
- 整理归档：`绝命毒师 (2008)/Season 01/绝命毒师 - S01E01 - Pilot.mkv`
- 产物：同目录 `绝命毒师 - S01E01 - Pilot.nfo`、`绝命毒师 - S01E01 - Pilot-thumb.jpg`；剧集目录 `tvshow.nfo`、`poster.jpg`、`fanart.jpg`、`Season 01/season01-poster.jpg`。

输入：`Show.S01E01-E02.mkv`（单集标题 `Pilot` / `Cat's in the Bag...`）

- 原地重命名：`Show - S01E01-E02 - Pilot & Cat's in the Bag....mkv`
- 分集 NFO：一个文件、两个 `<episodedetails>` 块。

### C. 状态机

任务：

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running
    running --> succeeded
    running --> partial
    running --> failed
    running --> canceled
    running --> interrupted
    interrupted --> running: 续跑
    failed --> running: 重试
    partial --> running: 重试失败项
```

执行计划：

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> confirmed
    confirmed --> executing
    executing --> completed
    executing --> partial
    executing --> failed
    failed --> executing: 重试失败项
    completed --> undoing: 撤销
    partial --> undoing: 撤销
    undoing --> undone
    undoing --> partially_undone
```
