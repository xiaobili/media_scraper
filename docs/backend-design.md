# 媒体库整理与刮削工具 · 后端设计文档

| 项 | 内容 |
| --- | --- |
| 文档版本 | v1.0 |
| 日期 | 2026-11-25 |
| 状态 | 设计基线（基于需求文档 v1.0 与后端设计问答） |
| 需求基线 | [`docs/requirements.md`](./requirements.md) |
| 术语 | [`GLOSSARY.md`](../GLOSSARY.md) |
| 数据库 DDL | [`docs/db/schema.sql`](./db/schema.sql)（可执行、已校验） |
| 关键决策 | [`docs/adr/`](./adr/) |

---

## 1. 目标与约束

### 1.1 设计目标

- 单管理员、自托管、单容器运行；本地目录与 OpenList 两类媒体源共享同一套扫描、匹配、刮削、计划、执行、撤销模型。
- 任何写操作都可预览、可撤销；默认零覆盖；执行失败不产生半写文件。
- 领域规则（解析、评分、模板、NFO、计划、撤销）与框架、数据库、外部 API 解耦，可独立测试。
- 在单库 5 万文件规模下，扫描、匹配与写入可完成且进度可见。
- API 具备完整 OpenAPI 描述，前端可生成类型并直接联调。

### 1.2 关键约束

| 约束 | 决策 |
| --- | --- |
| 运行形态 | 单进程、单 Uvicorn worker；禁止多 worker |
| 并发模型 | 同步核心 + 有界线程池；SSE 使用 async |
| 数据库 | SQLite ≥ 3.51.3（镜像内固定 3.54.0），WAL，STRICT 表 |
| 任务队列 | `tasks` 表 + 租约/心跳，无 Redis / Celery |
| 解析引擎 | guessit 4.5.5 + 中文/目录补全包装层 |
| 外部 I/O | 同步 `httpx`，按提供方限速与退避 |
| 密码 | Argon2id |
| 凭据 | AES-256-GCM，密钥来自 `MS_APP_SECRET` 或 `data/secret.key` |
| 前端 | Vue 3 + TypeScript，静态资源由后端提供（见前端设计文档） |

### 1.3 非目标

- 多副本 / 水平扩展；v1 的单进程任务模型不支持。
- 视频下载、转码、内容分析；OpenList 视频永不下载。
- 多用户、权限体系、OAuth 登录。
- 分布式事务；跨聚合一致性由应用服务与补偿操作保证。

---

## 2. 架构总览

### 2.1 分层与依赖规则

```mermaid
flowchart TB
    API["api<br/>FastAPI 路由 / Pydantic DTO / 鉴权 / SSE"]
    APP["application<br/>用例服务 / 端口接口 / 事务边界"]
    DOM["domain<br/>实体 / 值对象 / 领域服务 / 规则"]
    ADP["adapters<br/>SQLite / guessit / TMDB / Bangumi / 本地 FS / OpenList"]
    WRK["workers<br/>任务认领 / 心跳 / 调度 / 进程池"]

    API --> APP
    APP --> DOM
    ADP --> APP
    ADP --> DOM
    WRK --> APP
    WRK --> ADP

    style DOM fill:#eef7ee,stroke:#3a7d44
    style APP fill:#eef2fb,stroke:#3b5bdb
    style API fill:#fff7e6,stroke:#b7791f
    style ADP fill:#f7eef7,stroke:#7b3f7b
    style WRK fill:#eefafa,stroke:#2c7a7b
```

依赖规则：

1. `domain` 只依赖标准库；不导入 FastAPI、SQLAlchemy、httpx、guessit。
2. `application` 依赖 `domain` 与自身定义的端口；不导入具体适配器。
3. `adapters` 实现 `application.ports`；可依赖 `domain`，不得被 `application` 反向导入。
4. `api` 只调用 `application`；不直接使用 SQLAlchemy 或外部客户端。
5. `main.py` 是唯一组装点（composition root）。
6. 用架构测试扫描 AST 导入，违反上述规则即失败。

### 2.2 运行时拓扑

```mermaid
flowchart LR
    B["浏览器 SPA"] -->|HTTP / SSE| F["FastAPI<br/>1 个 Uvicorn worker"]
    F --> TP["API 线程池<br/>上限 16"]
    F --> SSE["SSE EventBroker<br/>async"]
    TP --> APP["应用服务"]
    WRK["任务线程池<br/>默认 4"] --> APP
    APP --> REPO["仓储 / UnitOfWork"]
    REPO --> DB[("SQLite<br/>WAL + STRICT")]
    WRK --> PP["解析进程池<br/>min(4, CPU)"]
    PP --> GS["guessit 4.5.5"]
    APP --> ST["StorageBackend"]
    ST --> LFS["本地文件系统"]
    ST --> OL["OpenList HTTP API"]
    APP --> MP["MetadataProvider"]
    MP --> TMDB["TMDB API"]
    MP --> BGM["Bangumi API"]
    APP --> IMG["ImageFetcher"]
    IMG --> CDN["图片 CDN"]
```

### 2.3 为什么是同步核心

SQLAlchemy 官方 SQLite 方言指出 aiosqlite 并非真正非阻塞 I/O，定位偏向测试与原型。本应用是单管理员、低并发、I/O 密集型；采用同步 SQLAlchemy + 同步 httpx + 有界线程池：

- 领域层与用例层不出现 `async/await`，事务边界清晰、调试简单。
- SQLite 写入通过进程级写锁串行化，天然规避 `database is locked`。
- SSE 端点仍为 async，从进程内事件总线读取，不占用线程池。
- 未来若迁移 PostgreSQL 并需要高并发，可在适配器层替换为异步实现，领域与用例接口不变。

---

## 3. 模块与目录结构

```text
backend/
├── pyproject.toml
├── uv.lock
├── alembic.ini
├── Dockerfile
├── app/
│   ├── main.py                    # create_app(), lifespan, 组装
│   ├── config.py                  # pydantic-settings，MS_* 环境变量
│   ├── logging.py                 # JSON 日志、request_id/task_id 上下文
│   ├── clock.py                   # Clock 端口与系统实现
│   ├── errors.py                  # AppError、错误码、异常映射
│   ├── api/
│   │   ├── deps.py                # 会话、CSRF、分页、服务依赖
│   │   ├── envelope.py            # ApiResponse[T] / PagedData[T] / ErrorResponse
│   │   ├── exception_handlers.py
│   │   ├── sse.py                 # /events 端点
│   │   └── v1/
│   │       ├── auth.py
│   │       ├── sources.py
│   │       ├── libraries.py
│   │       ├── series.py
│   │       ├── media_files.py
│   │       ├── plans.py
│   │       ├── tasks.py
│   │       ├── providers.py
│   │       ├── settings.py
│   │       └── schemas/           # 每模块的请求/响应模型
│   ├── application/
│   │   ├── ports/
│   │   │   ├── repositories.py    # 各聚合仓储接口
│   │   │   ├── unit_of_work.py
│   │   │   ├── metadata_provider.py
│   │   │   ├── storage.py
│   │   │   ├── image_fetcher.py
│   │   │   ├── secret_cipher.py
│   │   │   ├── event_publisher.py
│   │   │   └── parser_pool.py
│   │   ├── dto.py                 # 用例入参/出参（非 Pydantic）
│   │   ├── auth_service.py
│   │   ├── source_service.py
│   │   ├── library_service.py
│   │   ├── scan_service.py
│   │   ├── match_service.py
│   │   ├── scrape_service.py
│   │   ├── plan_service.py
│   │   ├── execute_service.py
│   │   ├── undo_service.py
│   │   ├── task_service.py
│   │   └── cleanup_service.py
│   ├── domain/
│   │   ├── errors.py
│   │   ├── models/
│   │   │   ├── endpoint.py
│   │   │   ├── library.py
│   │   │   ├── series.py
│   │   │   ├── media_file.py
│   │   │   ├── plan.py
│   │   │   ├── task.py
│   │   │   └── operation.py
│   │   ├── values/
│   │   │   ├── media_type.py
│   │   │   ├── provider.py
│   │   │   ├── match.py
│   │   │   ├── paths.py
│   │   │   ├── episode_range.py
│   │   │   ├── parse_result.py
│   │   │   ├── capabilities.py
│   │   │   ├── exclusions.py
│   │   │   └── template.py
│   │   └── services/
│   │       ├── title_normalizer.py
│   │       ├── match_scorer.py
│   │       ├── template_renderer.py
│   │       ├── nfo_builder.py
│   │       ├── sanitizer.py
│   │       ├── exclusions.py
│   │       └── plan_builder.py
│   ├── adapters/
│   │   ├── db/
│   │   │   ├── engine.py          # PRAGMA、版本断言、写锁
│   │   │   ├── tables.py          # SQLAlchemy ORM 映射
│   │   │   ├── mappers.py         # ORM ↔ domain
│   │   │   ├── uow.py
│   │   │   ├── repositories/
│   │   │   └── migrations/        # Alembic
│   │   ├── providers/
│   │   │   ├── base.py            # httpx、限速、重试、错误归一化
│   │   │   ├── tmdb.py
│   │   │   ├── bangumi.py
│   │   │   └── cached.py
│   │   ├── storage/
│   │   │   ├── base.py
│   │   │   ├── local.py
│   │   │   └── openlist.py
│   │   ├── parsing/
│   │   │   ├── guessit_parser.py  # 前置归一化 + guessit + 后处理
│   │   │   └── process_pool.py
│   │   ├── images.py
│   │   ├── secrets.py
│   │   └── events.py              # 进程内 SSE 事件总线
│   └── workers/
│       ├── runner.py
│       ├── registry.py
│       ├── heartbeat.py
│       ├── locks.py
│       └── handlers/
│           ├── scan.py
│           ├── match.py
│           ├── scrape.py
│           ├── plan.py
│           ├── execute.py
│           ├── undo.py
│           └── cleanup.py
└── tests/
    ├── unit/
    ├── integration/
    ├── contract/
    ├── e2e/
    └── fixtures/
```

---

## 4. 领域模型

### 4.1 建模约定

- 领域对象使用标准库 `dataclass` / `StrEnum`；不使用 Pydantic、ORM 基类或框架注解。
- 值对象不可变（`frozen=True, slots=True`），构造时校验；实体可变，但状态迁移通过显式方法。
- 聚合外部只通过聚合根访问；仓储一次加载完整聚合。
- 跨聚合引用只用 ID；不建立 ORM 关系导航。
- 领域层不发布事件；由应用服务在事务提交后发布 SSE 事件。
- 标识统一为 `int`；时间统一为 UTC epoch 毫秒；路径统一为 POSIX 绝对路径。

### 4.2 聚合总览

```mermaid
classDiagram
    class SourceEndpoint {
      +int id
      +str name
      +EndpointType type
      +str base
      +Capabilities capabilities
      +bool writable
      +preflight() Capabilities
    }
    class Library {
      +int id
      +int endpoint_id
      +str root_path
      +MediaType media_type
      +ProviderConfig providers
      +ExclusionRules exclusions
      +TemplateSet templates
      +bool auto_execute
      +bool writable
    }
    class Series {
      +int id
      +int library_id
      +str folder_path
      +str parsed_title
      +int? year
      +MediaType media_type
      +Match? match
      +SeriesMetadata? metadata
      +Season[] seasons
      +lock_match(provider, id)
      +apply_metadata(metadata)
    }
    class Season {
      +int season_number
      +str? name
      +Episode[] episodes
    }
    class Episode {
      +int number
      +str? title
      +str? air_date
    }
    class MediaFile {
      +int id
      +int library_id
      +int? series_id
      +str path
      +int size
      +int mtime
      +EpisodeRange? range
      +ParseState parse_state
      +IndexState index_state
      +mark_missing()
      +reparse(result)
    }
    class Plan {
      +int id
      +PlanMode mode
      +PlanStatus status
      +PlanItem[] items
      +confirm()
      +start()
      +finish(summary)
    }
    class PlanItem {
      +int id
      +int media_file_id
      +PlanAction action
      +str src
      +str dst
      +Sidecar[] sidecars
      +ItemStatus status
    }
    class Task {
      +int id
      +TaskType type
      +TaskStatus status
      +float progress
      +lease()
      +heartbeat()
      +request_cancel()
      +finish(status)
    }
    class Operation {
      +int id
      +int plan_item_id
      +int seq
      +OperationType type
      +str src
      +str dst
      +bool created_object
    }

    SourceEndpoint "1" --> "*" Library : hosts
    Library "1" --> "*" Series : contains
    Library "1" --> "*" MediaFile : indexes
    Series "1" --> "*" Season : has
    Season "1" --> "*" Episode : has
    Series "1" --> "*" MediaFile : groups
    Plan "1" --> "*" PlanItem : contains
    PlanItem "1" --> "*" Operation : records
    Task ..> Plan : executes
    Task ..> Library : targets
```

### 4.3 聚合根与不变量

#### SourceEndpoint

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | |
| `name` | str | 唯一 |
| `type` | `local \| openlist` | |
| `base` | `base_path \| base_url` | 本地为允许的基础目录；OpenList 为 Base URL |
| `auth` | `EndpointAuth?` | OpenList 的 token/密码模式；本地为空 |
| `capabilities` | `Capabilities` | 可列出、可写、可上传、驱动类型、上次检测时间 |
| `writable` | bool | 由写入预检得出 |

不变量：

- 本地端点必须有 `base_path` 且为绝对路径；OpenList 必须有 `http(s)` Base URL 与认证方式。
- 库根路径必须位于本地端点基础目录内；OpenList 路径必须以 `/` 开头。
- 只读端点上的库标记为只读，执行入口在应用层拒绝。

#### Library

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` / `name` | int / str | |
| `endpoint_id` | int | |
| `root_path` | str | 端点内绝对路径 |
| `media_type` | `tv \| anime \| movie` | |
| `providers` | `ProviderConfig` | 默认源 + 回退链 + 语言 |
| `exclusions` | `ExclusionRules` | 扩展名、目录、关键字、大小阈值、通配符 |
| `templates` | `TemplateSet` | 原地重命名 / 整理归档模板 |
| `execution_concurrency` | int | 执行条目并发，1–16，默认 4；OpenList 实际 `min(值, 4)` |
| `write_options` | `WriteOptions` | NFO 写入 / 图片写入开关（图片含四个子开关） |
| `scan_schedule` | str? | cron，M4 生效 |
| `auto_execute` | bool | 默认 false |
| `writable` | bool | 来自端点能力预检 |

不变量：

- 同一端点上的库根路径不得重叠（祖先/后代关系）；默认拒绝，强制创建需记录审计。
- 排除规则不得为空导致扫描根目录；至少保留默认排除。
- 模板必须可渲染，且包含 `{ext}` 或等价扩展名占位。
- 写入开关在生成计划时快照进计划产物；执行阶段不再读取库级开关。
- 执行并发为库级 1–16，默认 4；OpenList 实际取 `min(值, 4)`。

#### Series

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` / `library_id` | int | |
| `folder_path` | str | 剧集级产物目录 |
| `parsed_title` / `year` | str / int? | 解析结果 |
| `media_type` | 枚举 | |
| `match` | `Match?` | provider、subject_id、confidence、state、锁定 |
| `metadata` | `SeriesMetadata?` | 标题、原名、简介、首播、状态、评分、类型、制片方、外部 ID、海报/背景 URL |
| `seasons` | `Season[]` | 含 `Episode[]` |

不变量：

- `match_state` 为 `matched/locked` 时必须有 provider 与 subject id。
- `locked` 的置信度固定为 1.0；重新扫描/自动匹配不得覆盖。
- 持久化以 `match_state = 'locked'` 表示 `Match.locked`，不单独存储布尔列；API 输出时映射为 `locked: true`。
- 同一库内 `(folder_path_key, parsed_title_key)` 唯一。
- 多集文件的每一集在 `episodes` 中独立存在。

#### MediaFile

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` / `library_id` / `series_id?` | int | |
| `path` / `parent_path` / `name` / `ext` | str | 原始路径与冗余字段 |
| `size_bytes` / `mtime_ms` | int | 增量扫描与执行前校验 |
| `season_number` / `episode_start` / `episode_end` | int? | |
| `quality` / `source_tag` / `video_codec` / `audio_codec` / `release_group` / `subtitle_language` / `version` | str? | 模板与诊断 |
| `parse_state` | `pending \| parsed \| unrecognized \| manual` | |
| `index_state` | `active \| missing \| removed` | |

不变量：

- `episode_end >= episode_start`；区间必须连续。
- `parsed/manual` 状态必须有 `series_id`。
- 唯一键为 `(endpoint_id, path_key)`。
- 路径必须位于库根路径之内。

#### Plan / PlanItem / Operation

| 对象 | 关键字段 | 不变量 |
| --- | --- | --- |
| `Plan` | `kind(apply/undo)`、`mode(rename_in_place/archive)`、`status`、`undo_of_plan_id` | 撤销计划的 `undo_of_plan_id` 必填；状态迁移见 4.5 |
| `PlanItem` | `media_file_id`、`action(rename/archive/undo)`、`src`、`dst`、`sidecars`、`status` | 同一计划内每个媒体文件只有一条；`dst` 不得跨端点 |
| `Operation` | `plan_item_id`、`seq`、`op_type`、`src`、`dst`、`created_object`、`status` | 只追加；`(plan_item_id, seq)` 唯一；撤销依据 |

不变量：

- 计划只能包含已解析且已匹配的媒体文件（或撤销计划的反向条目）。
- 执行前必须校验 `src` 的大小与修改时间；不匹配则跳过。
- 冲突（目标被不同文件占用）默认跳过；源与目标为同一文件时跳过视频变更，但仍写入已启用的单集级产物；覆盖需计划级显式开关。
- 跨端点移动一律拒绝。
- 撤销只删除 `created_object = true` 的文件；不触碰既有文件。

#### Task

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` / `type` | int / 枚举 | scan/match/scrape/plan/execute/undo/cleanup |
| `status` | 枚举 | pending/running/succeeded/partial/failed/canceled/interrupted |
| `progress` | 0–1 | |
| `lease_owner` / `lease_expires_at_ms` / `heartbeat_at_ms` | | 单进程多线程下的任务租约 |
| `cancel_requested` | bool | 在条目边界生效 |
| `retry_of_task_id` | int? | 重试链 |

不变量：

- `running` 必须有 `lease_owner`。
- 状态迁移只能沿 4.5 定义的方向；条件更新带 `row_version`。
- 取消不会中断已提交的单个文件操作；当前操作完成后停止。

### 4.4 值对象

| 值对象 | 字段 / 规则 |
| --- | --- |
| `MediaType` | `tv / anime / movie`；决定解析、匹配源与模板 |
| `ProviderKey` | `tmdb / bangumi` |
| `Match` | `provider`, `subject_id`, `confidence(0–1)`, `state`, `locked`; 锁定时 confidence=1.0 |
| `EpisodeRange` | `season`, `start`, `end`; `end >= start`; 仅连续区间 |
| `ParseResult` | title/year/season/range/episode_title/quality/source/codecs/group/subtitle_language/version/confidence |
| `Capabilities` | `can_list`, `can_write`, `can_upload`, `driver`, `checked_at`, `reason?` |
| `ExclusionRules` | 扩展名集合、目录名集合、关键字、最小字节数、通配符 |
| `ProviderConfig` | 默认源、回退链、语言、图片开关 |
| `NameTemplate` | 字符串 + 变量白名单；渲染后必须通过清洗 |
| `PathKey` | NFC + casefold + 分隔符归一化后的比较键 |
| `TaskProgress` | `done`, `total`, `failed`, `percent`; 不变量 0 ≤ done ≤ total |

### 4.5 状态机

任务：

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running: claim
    running --> succeeded
    running --> partial
    running --> failed
    running --> canceled
    running --> interrupted: lease expired / restart
    interrupted --> pending: 续跑（新任务）
    failed --> pending: 重试（新任务）
    partial --> pending: 重试失败项（新任务）
```

执行计划：

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> confirmed: 人工确认 / 自动执行
    confirmed --> executing: 创建 execute 任务
    executing --> completed
    executing --> partial
    executing --> failed
    executing --> canceled
    failed --> executing: 重试失败项
    partial --> executing: 重试失败项
    completed --> undoing: 创建撤销计划
    partial --> undoing: 创建撤销计划
    undoing --> undone
    undoing --> partially_undone
```

计划条目：`pending → skipped | succeeded | failed`；`succeeded → undone`（撤销时）。

### 4.6 领域服务

| 服务 | 职责 | 依赖 |
| --- | --- | --- |
| `TitleNormalizer` | 全半角、空白、标点、冠词、大小写归一化 | 标准库 |
| `MatchScorer` | 标题/年份/分集覆盖/类型评分；阈值判定 | 纯函数 |
| `TemplateRenderer` | 变量替换、空段折叠、非法字符清洗、长度限制 | `NameTemplate` |
| `NfoBuilder` | 由 `SeriesMetadata + seasons + episodes` 生成 NFO 文本 | XML 转义 |
| `Exclusions` | 文件/目录是否被排除 | 纯函数 |
| `PlanBuilder` | 由剧集、媒体文件、模板生成 `Plan + PlanItem` | 模板、路径校验 |
| `PathGuard` | 路径归一化、根路径限制、`..` 与符号链接逃逸检查 | 纯函数 + 适配器 |

解析器不是领域服务：它是一个端口 `FilenameParser`，由 `adapters/parsing/guessit_parser.py` 实现；领域层只使用 `ParseResult`。

---

## 5. 解析设计（guessit）

### 5.1 处理管线

```mermaid
flowchart LR
    A["相对路径 + 库媒体类型"] --> B["前置归一化"]
    B --> C["guessit 4.5.5<br/>在解析进程池内"]
    C --> D["后处理与纠错"]
    D --> E["ParseResult"]
    E --> F["解析置信度"]
    E --> G["媒体文件索引 / 剧集分组"]
```

解析进程池：

- `ProcessPoolExecutor(max_workers=min(MS_PARSE_WORKERS, cpu_count()))`，默认 `min(4, CPU)`。
- 每次提交一批（默认 200 个）`ParseRequest(relative_path, media_type, library_root)`。
- 子进程只做纯 CPU 解析，不接触数据库、网络或日志句柄；返回普通 `dict`/dataclass。
- 主进程负责写索引与事件；进程池在 lifespan 中创建与关闭。
- 实测：单线程约 7–8 ms/文件；4 worker 约 2.3 ms/文件；5 万文件约 2 分钟（4 核基准）。

### 5.2 前置归一化

guessit 已能处理大部分中英文命名，但以下情况需要包装层修正：

| 输入形态 | 归一化动作 |
| --- | --- |
| `【字幕组】Show - 01 [1080p].mkv` | `【】` → `[]`，让 guessit 识别 release_group |
| `Show 第1季 第01-02集.mkv` | 中文区间重写为 `Show S01E01-E02.mkv`（季号来自文件名或目录） |
| `Show 第01-02集.mkv`（无季） | 重写为 `Show E01-E02.mkv`，季号由目录补全 |
| `Show SP01.mkv` | 重写为 `Show S00E01.mkv`，并标记特别篇 |
| `Show 特别篇 01.mkv` | 剥离“特别篇”，重写为 `Show S00E01.mkv` |
| `Show OVA 01.mkv` | guessit 给出 `other=Original Animated Video`；后处理映射为 `S00E0N` |
| `Show/S01/01.mp4` | 不做重写，直接传相对路径，guessit 使用目录季号 |
| 全角数字/字母 | 转半角后再解析 |
| 扩展名大小写 | 小写化后再解析，原扩展名保留 |

注意：归一化只改变传给 guessit 的字符串，不改变原始路径；索引始终保存真实路径。

### 5.3 guessit 调用

```python
guessit.guessit(normalized_relative_path, options={"type": "episode"})
```

- 电视剧/动漫库传 `type="episode"`；电影库不传或传 `type="movie"`。
- 相对路径以库根为基准，避免容器挂载路径污染标题。
- 不启用 `advanced`；`no_user_config` 按部署可配，默认关闭以保证行为一致。

### 5.4 后处理与字段映射

| guessit 键 | 领域字段 | 规则 |
| --- | --- | --- |
| `title` | `parsed_title` | 清洗括号组、尾部标记、`特别篇/OVA`；为空或疑似单集标题时用剧集目录名 |
| `year` | `parsed_year` | 1800–2200 之外丢弃 |
| `season` | `season_number` | 缺失时：电视剧/动漫默认 1；特别篇为 0；电影为 1 |
| `episode`（int） | `episode_start = end` | |
| `episode`（list） | `episode_start/end` | 必须连续；非连续判为未识别 |
| `episode_title` | `episode_title_hint` | 若包含中文区间残留，交由前置规则处理 |
| `screen_size` | `quality` | `4k` 由 guessit 归一为 `2160p` |
| `source` | `source_tag` | 如 `Blu-ray`、`Web`、`HDTV` |
| `video_codec` / `audio_codec` | 对应字段 | |
| `release_group` | `release_group` | 若值为 `CHS/CHT/GB/BIG5/简繁`，改为字幕语言；组名取第一个括号或末尾连字符 |
| `other` | 特别篇标记 | `Original Animated Video` → 季 0 |
| `version` | `version` | 如 `v2`；默认模板不输出，冲突时报告 |
| `container` | `ext` | 以真实扩展名为准 |

剧集目录推断：

- 父目录匹配 `Season 01`、`S01`、`第一季`、`第1季` 等 → 剧集目录为父目录的父目录。
- 否则视频所在目录为剧集目录。
- 若无剧名（`01.mp4`），剧名取剧集目录名；剧集目录为库根时，标记为“松散文件”，默认只写单集 NFO，不写剧集级 NFO/海报。

解析置信度：

| 条件 | 置信度 |
| --- | --- |
| 明确季集 + 剧名 + 目录一致 | 1.0 |
| 明确季集，缺剧名或目录 | 0.9 |
| 纯集号 + 目录补全 | 0.7 |
| 仅有季号、无集号（季包） | 0.3 → 未识别 |
| 无法得到季集（剧集/动漫库） | 0.0 → 未识别 |

### 5.5 guessit 已知差异（必须由包装层处理）

| 输入 | guessit 输出 | 处理 |
| --- | --- | --- |
| `s01e03.pilot.hdtv.mkv`（无目录） | `title="pilot"` | 有目录时传入相对路径，guessit 返回 `title="Show"`, `episode_title="pilot"` |
| `Show SP01.mkv` | `type=movie`, `title="SP01"` | 前置规则改写为 `S00E01` |
| `Show 第01-02集.mkv` | `type=movie`, 标题含区间 | 前置规则改写为 `E01-E02` |
| `Show S01.mkv` | `type=episode`, 有季无集 | 判为未识别/季包，不生成单集计划 |
| `Show.S01E01-E02.E03.mkv` | `episode=[1,2,3]` | 接受连续区间，生成 E01-E03 |
| `[Group] Show - 01 [1080p][CHS].mkv` | `release_group="CHS"` | 后处理把 `CHS` 当字幕语言，组名取第一个括号 |
| `Show/特别篇/01.mp4` | `title="特别篇"` | 特别篇目录检测：标题取上一级，季 0 |
| `Show.OVA.01.mkv` | `other=Original Animated Video` | 季 0，特别篇 |
| `Show.2023.1080p.mkv` | `type=movie` | 在电视剧库中无季集 → 未识别；电影库正常 |

### 5.6 许可证与升级

- guessit 4.5.5，**LGPL-3.0-or-later**；镜像中附带许可证文本与源码获取说明，不修改库源码。
- guessit 升级可能改变解析结果：`tests/unit/parsing/golden` 固定输入期望输出；升级必须跑全量 golden 并人工审阅差异。
- 解析器版本写入启动日志与 `/healthz` 详情，便于排障。

---

## 6. 数据库设计

### 6.1 约定

| 项 | 约定 |
| --- | --- |
| 引擎 | SQLite ≥ 3.51.3；镜像固定 3.54.0；启动断言版本 |
| 表 | 全部 `STRICT`；外键开启；WAL；`synchronous=NORMAL`；`busy_timeout=5000` |
| 主键 | `INTEGER PRIMARY KEY`；历史表不物理删除，避免 ID 复用影响审计 |
| 时间 | UTC epoch 毫秒 `INTEGER`；日历日期用 `YYYY-MM-DD` `TEXT` |
| 布尔 | `INTEGER` 0/1 + CHECK |
| 枚举 | `TEXT` + CHECK（不使用 SQLite 原生枚举） |
| JSON | `TEXT` + `json_valid()` CHECK；应用层校验 schema |
| 路径 | 原始 `path` + 归一化 `path_key`（NFC + casefold + 分隔符归一化） |
| 乐观锁 | 可变聚合带 `row_version`；条件更新 |
| 写并发 | 进程级单写锁；短事务；批量写入 |

### 6.2 表清单

完整 DDL 见 [`docs/db/schema.sql`](./db/schema.sql)。表与职责：

| 表 | 职责 | 关键约束/索引 |
| --- | --- | --- |
| `users` | 管理员账号 | `username` 唯一 |
| `sessions` | 服务端会话与 CSRF | 过期索引 |
| `source_endpoints` | 本地/OpenList 端点、能力、加密凭据 | 类型与字段一致性 CHECK |
| `libraries` | 库配置、排除、模板、回退链 | `(endpoint_id, root_path_key)` 唯一 |
| `series` | 剧集、匹配、规范化元数据 | `(library_id, folder_path_key, parsed_title_key)` 唯一 |
| `seasons` | 季元数据 | `(series_id, season_number)` 唯一 |
| `episodes` | 单集元数据 | `(season_id, episode_number)` 唯一 |
| `media_files` | 文件索引、解析结果、状态 | `(endpoint_id, path_key)` 唯一 |
| `plans` | 执行/撤销计划 | 状态、`undo_of_plan_id` |
| `plan_items` | 每条变更 | `(plan_id, media_file_id)` 唯一 |
| `tasks` | 后台任务、租约、进度 | 状态/租约索引 |
| `operations` | 只追加文件操作 | `(plan_item_id, seq)` 唯一 |
| `provider_cache` | 原始响应与 TTL | 复合主键、过期索引 |
| `settings` | 系统设置（可加密） | key 主键 |
| `audit_events` | 安全与自动执行审计 | 时间/事件索引 |
| `v_library_stats` | 库统计只读视图 | — |

### 6.3 关键设计说明

- **剧集分组**：`series` 以 `(library_id, folder_path_key, parsed_title_key)` 去重。结构化目录下 `parsed_title` 取剧集目录名；松散文件取文件解析出的剧名。这样库根下的多部剧不会合并为一个剧集。
- **匹配与元数据分离**：`series` 保存匹配状态与 NFO 需要的规范化字段；`seasons`/`episodes` 保存分集；`provider_cache` 保存原始 JSON。重新刮削覆盖规范化字段，但保留 `locked` 匹配。
- **计划与操作分离**：`plan_items` 是“打算做什么”，`operations` 是“实际做了什么”。撤销只依赖 `operations`，不依赖重新解析。
- **只追加**：`operations`、`audit_events` 不更新/删除；`plans` 只迁移状态；`media_files` 用 `index_state` 标记消失，不物理删除被引用的行。
- **JSON 列**：见附录 C 的 schema；应用层用 Pydantic 校验后再写入。

### 6.4 路径键

```python
def path_key(path: str) -> str:
    p = unicodedata.normalize("NFC", path).replace("\\", "/")
    p = re.sub(r"/+", "/", p)
    if len(p) > 1:
        p = p.rstrip("/")
    return p.casefold()
```

- 本地路径在容器内为 POSIX 绝对路径；不支持 Windows 路径。
- `path_key` 只用于比较与唯一约束，原始 `path` 用于实际文件操作。
- 大小写不敏感、NFC/NFD 差异、重复分隔符都会映射到同一个 key，从而在计划阶段检出冲突。

### 6.5 事务边界

| 用例 | 事务 |
| --- | --- |
| 创建/更新库、端点 | 单聚合，单事务 |
| 扫描一批文件 | 每批（默认 200）一个事务：upsert series / media_files / seasons / episodes |
| 生成计划 | 一个事务写 `plans + plan_items` |
| 执行单个计划条目 | 一个事务写 `operations` 并更新 item；文件操作在事务外完成，操作记录在成功/失败后写入 |
| 撤销单个条目 | 同上，写入撤销计划的 `operations` |
| 任务进度 | 独立短事务，避免与业务写入耦合 |

文件操作与数据库写入不能原子提交，因此采用“先执行、后记录、可重放”的策略：

- 每个操作有稳定的 `(plan_item_id, seq)`；重试时已成功的操作直接跳过。
- 执行前校验源文件状态；执行后记录目标路径、大小、mtime。
- 失败时记录 `operations.status=failed`，计划条目为 `failed`；不会假装成功。

### 6.6 迁移策略

- SQLAlchemy 2.1.9 使用 `Table(..., sqlite_strict=True)` 声明 STRICT 表（已实测可生成 `STRICT` 后缀）；ORM 表声明与 `schema.sql` 保持同构。
- Alembic 初始迁移与 `schema.sql` 完全一致；`schema.sql` 作为可执行基线，CI 用 `sqlite3` 建库并与迁移结果比对表/索引/约束。
- 后续迁移只做加法（新增列/表/索引）；破坏性变更必须提供备份与回滚说明。
- 启动时由入口脚本执行 `alembic upgrade head`，失败则拒绝启动。
- 升级前自动备份：`VACUUM INTO '/data/backups/pre-upgrade-<version>.db'`（M4 提供脚本，M1 文档说明手动备份）。

### 6.7 典型查询

审核队列：

```sql
SELECT s.id, s.parsed_title, s.parsed_year, s.match_state, s.confidence, s.poster_url
FROM series s
WHERE s.library_id = :library_id
  AND s.match_state IN ('unmatched', 'low_confidence')
ORDER BY s.confidence ASC, s.parsed_title
LIMIT :limit OFFSET :offset;
```

可执行文件：

```sql
SELECT mf.*
FROM media_files mf
JOIN series s ON s.id = mf.series_id
WHERE mf.library_id = :library_id
  AND mf.index_state = 'active'
  AND mf.parse_state IN ('parsed', 'manual')
  AND s.match_state IN ('matched', 'locked')
  AND mf.id > :cursor
ORDER BY mf.id
LIMIT :batch;
```

计划创建请求可选传入 `series_ids`；省略时使用媒体库内全部可执行剧集，传入时仅在这些 ID 中应用上述文件与匹配状态筛选。空列表不会退化为全库计划。

任务认领：

```sql
UPDATE tasks
SET status = 'running',
    lease_owner = :owner,
    lease_expires_at_ms = :now + 60000,
    heartbeat_at_ms = :now,
    started_at_ms = COALESCE(started_at_ms, :now),
    updated_at_ms = :now,
    row_version = row_version + 1
WHERE id = (
    SELECT id FROM tasks
    WHERE status = 'pending'
      AND (lease_expires_at_ms IS NULL OR lease_expires_at_ms < :now)
    ORDER BY created_at_ms
    LIMIT 1
)
RETURNING id, type, library_id, plan_id, params_json;
```

---

## 7. 用例流程

### 7.1 扫描

```mermaid
sequenceDiagram
    participant UI
    participant API
    participant TS as TaskService
    participant W as Worker
    participant S as ScanService
    participant ST as StorageBackend
    participant PP as ParsePool
    participant DB

    UI->>API: POST /libraries/{id}/scan
    API->>TS: enqueue(scan, params)
    TS->>DB: INSERT task(pending)
    API-->>UI: task_id
    W->>DB: claim task (UPDATE ... RETURNING)
    W->>S: run(task_id, params)
    S->>ST: list(root/subdir) 递归分页
    loop 每 200 个文件
        S->>PP: parse batch(relative paths, media_type)
        PP-->>S: ParseResult[]
        S->>DB: upsert series/media_files (单事务)
        S->>UI: SSE task.progress
    end
    S->>DB: 标记缺失文件、更新统计
    S->>DB: task = succeeded/partial
    S-->>UI: SSE task.finished
```

关键点：

- 扫描阶段不访问元数据源；匹配是独立任务。
- 目录遍历流式进行，不把整库文件列表加载进内存。
- OpenList 扫描强制刷新每个目录的首次列表请求，后续分页不刷新，避免缓存中的已删除条目重新进入索引。
- 每一批解析与写入后更新进度；取消请求在批次边界检查。
- 全库扫描结束时，将本库中 `last_scan_task_id != 当前任务` 的 `active` 文件标记为 `missing`；分目录扫描只处理该子树的路径前缀。
- 增量扫描只解析新增或 `size/mtime` 变化的文件；未变化文件复用索引。
- 外部改名：旧路径标记 `missing`，新路径插入；若同目录存在本工具生成的 NFO，则按 `uniqueid` 恢复匹配。

### 7.2 匹配与刮削

```mermaid
sequenceDiagram
    participant UI
    participant API
    participant MS as MatchService
    participant SS as ScrapeService
    participant P as MetadataProvider
    participant C as ProviderCache
    participant DB

    UI->>API: POST /libraries/{id}/tasks/match
    API->>DB: INSERT task
    Note over MS: Worker 执行
    MS->>P: search(title, year, media_type, language)
    P->>C: get(cache_key)
    C-->>P: hit / miss
    P-->>MS: candidates
    MS->>MS: MatchScorer
    MS->>DB: update series(match_state, confidence)
    UI->>API: PATCH /series/{id}/match (人工选择/锁定)
    API->>MS: lock(provider, subject_id)
    MS->>P: get details (校验 ID)
    MS->>DB: series(match_state=locked, confidence=1.0)
    UI->>API: POST /series/{id}/scrape
    API->>DB: INSERT task
    SS->>P: get series/season/episode (language fallback)
    SS->>DB: upsert seasons/episodes + series fields
    SS->>DB: provider_cache
```

关键点：

- 自动匹配只更新 `unmatched/low_confidence` 且未锁定的剧集。
- 人工选择立即锁定；锁定后自动匹配与重新扫描不覆盖。
- 刮削写入规范化字段和原始缓存；图片只记录 URL，实际下载在上传阶段完成，避免确认前产生文件。
- 动漫默认 `Bangumi → TMDB`；NFO 记录实际来源。
- 语言回退按字段补空：主语言为空才请求回退语言。

### 7.3 生成、确认与执行计划

```mermaid
sequenceDiagram
    participant UI
    participant API
    participant PS as PlanService
    participant ES as ExecuteService
    participant ST as StorageBackend
    participant DB

    UI->>API: POST /libraries/{id}/plans {mode}
    API->>PS: build(library, mode)
    PS->>DB: select eligible files + series metadata
    PS->>PS: TemplateRenderer + 冲突检测
    PS->>DB: INSERT plan(draft) + items
    API-->>UI: plan_id (预览)
    UI->>API: POST /plans/{id}/confirm
    API->>PS: confirm(plan)
    PS->>DB: plan=confirmed
    UI->>API: POST /plans/{id}/execute
    API->>DB: INSERT task(execute, plan_id)
    Note over ES: Worker 执行
    loop 每个 pending item
        ES->>ST: stat(src) 校验 size/mtime
        ES->>ST: mkdir / move|rename
        ES->>ST: upload sidecars (tmp → rename)
        ES->>DB: INSERT operations + update item
        ES->>UI: SSE plan.progress
    end
    ES->>DB: plan=completed/partial/failed
```

关键点：

- 计划生成只读：不创建目录、不上传。
- 目标路径由模板渲染并清洗；计划阶段用索引检测冲突，执行阶段再用存储后端确认。
- 执行顺序：建目录 → 移动/重命名视频 → 上传 NFO → 上传图片。
- 同文件条目按 NFC 归一化后的完整路径判等（大小写敏感）：不执行重命名，仍按开关写分集 NFO 与缩略图；仅大小写不同视为目标冲突。
- OpenList 上传使用临时名 + 重命名，避免媒体服务器读到半写文件；目录列表滞后的夸克系驱动直接上传最终名（ADR-0010）。
- 单条失败继续后续条目；计划标记 `partial`，支持只重跑失败条目。

### 7.4 撤销

```mermaid
sequenceDiagram
    participant UI
    participant API
    participant US as UndoService
    participant ST as StorageBackend
    participant DB

    UI->>API: POST /plans/{id}/undo
    API->>US: create undo plan
    US->>DB: 读取原计划 operations（成功项）
    US->>DB: INSERT plan(kind=undo, undo_of_plan_id)
    Note over US: Worker 执行
    loop 每个反向操作（逆序）
        US->>ST: stat 当前目标，校验 size/mtime
        alt 一致
            US->>ST: 反向 move/rename 或 delete(created_object)
            US->>DB: INSERT operation
        else 被外部修改
            US->>DB: item=skipped + 原因
        end
    end
    US->>DB: 原计划=undone/partially_undone
```

关键点：

- 只撤销 `completed/partial` 计划；撤销本身是新计划，可再次追溯。
- 反向操作按原 `operations.seq` 逆序执行。
- 只删除 `created_object=1` 的 NFO/图片/空目录；绝不删除用户既有文件。
- 当前状态与执行后不一致的条目拒绝撤销并报告；其余继续。
- 撤销计划同样有预览与确认？需求要求撤销是明确动作；设计为 API 调用即创建并执行（用户已在 UI 二次确认），但记录审计。若需要预览，可先生成 `kind=undo` 的 draft 计划，再确认执行；v1 采用“创建即确认、执行前逐条校验”，并在 UI 展示将撤销的条目。此差异需在实现时与前端约定。

---

## 8. 任务与 worker

### 8.1 线程与进程模型

| 执行单元 | 默认并发 | 职责 |
| --- | --- | --- |
| Uvicorn | 1 worker | HTTP/SSE，禁止多 worker |
| API 线程池 | 16 | 同步路由中的数据库与轻量逻辑 |
| 任务线程池 | 1（当前实现） | 扫描、匹配、刮削、计划、执行、撤销逐任务串行；执行任务内部按库级 `execution_concurrency` 并行条目 |
| 执行条目并发 | 库级 1–16，默认 4；OpenList `min(值, 4)` | 一次执行计划中同时处理的单集条目 |
| 解析进程池 | `min(4, CPU)` | guessit 纯 CPU 解析 |
| 数据库写锁 | 1 | 所有写事务串行化 |
| TMDB 限速 | 8 req/s，并发 4 | 搜索/详情 |
| Bangumi 限速 | 1 req/s | 搜索/详情/分集 |
| OpenList 每端点 | 4 并发 | 列目录/上传 |

### 8.2 任务生命周期

1. API 创建 `tasks` 行（`pending`），发布 `task.created`，返回 ID。
2. runner 线程每秒轮询，或用 `Event` 唤醒；用 6.7 的 `UPDATE ... RETURNING` 认领。
3. 认领后启动心跳线程，每 10 秒更新 `lease_expires_at_ms` 与 `heartbeat_at_ms`；租约 60 秒。
4. 处理器接收 `TaskContext`（task_id、params、progress 回调、cancel 检查）；在处理器的条目边界调用 `ctx.check_cancel()`。
5. 完成后写 `succeeded/partial/failed/canceled` 与结果摘要；发布 `task.finished`。
6. 进程重启：启动时把所有 `running` 且租约过期的任务标记为 `interrupted`；`pending` 任务继续可认领；`interrupted` 任务可由用户“续跑”生成新任务。
7. 重试生成新任务并设置 `retry_of_task_id`；原任务保留。

### 8.3 取消

- `cancel_requested=1` 后，处理器在下一个批次/条目边界停止。
- 已开始的单个文件操作不强制中断（避免半写）；完成后记录并停止。
- 已提交的操作保留，计划可撤销；取消的任务状态为 `canceled`。

### 8.4 幂等与重放

- 每个计划条目的操作序列由 `(plan_item_id, seq)` 唯一标识。
- 重跑时先查询已成功的 `operations`，跳过相同 `seq` 的操作。
- 文件操作前再次 `stat` 源与目标；已达成目标状态（如已重命名）则补记录并视为成功。
- 上传使用临时名 + 最终名；重复上传先检查最终文件是否存在及大小。

### 8.5 调度

- M1–M3 仅手动触发任务；M4 增加 cron 调度线程，读取 `libraries.scan_schedule`，到期创建扫描任务。
- 同一库同一时间最多一个扫描任务；同一计划同一时间最多一个执行/撤销任务；用数据库条件更新或进程内按 key 锁保证。

---

## 9. 适配器设计

### 9.1 元数据提供方端口

```python
class MetadataProvider(Protocol):
    key: ProviderKey

    def search(self, query: SearchQuery) -> list[Candidate]: ...
    def get_series(self, subject_id: str, language: LanguagePref) -> SeriesMetadata: ...
    def get_season(self, subject_id: str, season: int, language: LanguagePref) -> SeasonMetadata: ...
    def get_episodes(self, subject_id: str, season: int, language: LanguagePref) -> list[EpisodeMetadata]: ...
```

- `LanguagePref` 包含主语言与回退语言；适配器负责字段级补空。
- 适配器返回应用层 DTO，不返回原始 JSON；原始 JSON 写入 `provider_cache`。
- `ProviderRegistry` 按 `ProviderKey` 选择实现；未知 provider 抛领域错误。

### 9.2 TMDB 适配器

| 项 | 设计 |
| --- | --- |
| 基址 | `https://api.themoviedb.org/3`，可配置 |
| 鉴权 | v3 `api_key` 查询参数或 v4 Bearer；二选一 |
| 搜索 | `search/tv`、`search/movie`；`query/language/first_air_date_year/include_adult=false` |
| 详情 | `tv/{id}?append_to_response=external_ids,alternative_titles` |
| 分集 | `tv/{id}/season/{n}`；必要时 `.../episode/{e}` |
| 演职员 | `tv/{id}/aggregate_credits` |
| 图片 | `/configuration` 获取基址；poster `w500`、backdrop `w1280`、still `w300` |
| 语言 | 主语言 + 回退；字段级合并 |
| 限速 | 8 req/s、并发 4；429/5xx 指数退避，尊重 `Retry-After` |
| 空值 | `poster_path/backdrop_path/still_path/runtime/air_date` 可为 null |

### 9.3 Bangumi 适配器

| 项 | 设计 |
| --- | --- |
| 基址 | `https://api.bgm.tv/v0` |
| UA | 必填、含联系信息；默认占位符，设置页必须填写；测试连接校验 |
| 鉴权 | 公共数据无需 token；可选 Bearer |
| 搜索 | `POST /search/subjects`，`filter.type=[2]`，`sort=match` |
| 详情 | `GET /subjects/{id}` |
| 分集 | `GET /episodes?subject_id=&type=0&limit=200&offset=` |
| 图片 | `images.large` 绝对 URL |
| 限速 | 1 req/s；403/429 指数退避 |
| 映射 | 一个 subject ≈ 一季；特别篇 `type=1` 映射季 0 |

### 9.4 存储端口

```python
class StorageBackend(Protocol):
    def capabilities(self) -> Capabilities: ...
    def list(self, path: str) -> Iterable[Entry]: ...
    def stat(self, path: str) -> Entry: ...
    def mkdir(self, path: str) -> None: ...
    def rename(self, src: str, dst: str, overwrite: bool = False) -> None: ...
    def move(self, src: str, dst_dir: str, overwrite: bool = False) -> None: ...
    def upload(self, local_path: Path, dst: str, overwrite: bool = False) -> None: ...
    def delete(self, path: str) -> None: ...
    def exists(self, path: str) -> bool: ...
```

`PathGuard` 在应用层与适配器双重执行：

- 所有路径必须是端点/库根内的绝对 POSIX 路径；拒绝 `..`、空段、NUL 与越界前缀。
- 本地实现用 `realpath` 检查符号链接逃逸；不跟随库根之外的链接。
- OpenList 实现规范化后 URL 编码 `File-Path` 头；拒绝路径穿越。

### 9.5 本地存储

- 列目录：`os.scandir`，流式；不跟随越界符号链接。
- 写文件：同目录临时文件 → `fsync` → `os.replace`；确保不会留下半写文件。
- 重命名/移动：同文件系统用 `os.rename`；目标存在且不允许覆盖时失败。
- 目录创建：`os.makedirs(exist_ok=True)`，记录 `created_object`。
- 删除：仅用于撤销自建文件/空目录；删除前校验大小/修改时间。

### 9.6 OpenList 存储

| 操作 | API |
| --- | --- |
| 鉴权 | `POST /api/auth/login` → `Authorization: <JWT>`（无 Bearer 前缀） |
| 列目录 | `POST /api/fs/list`，`path/page/per_page`（默认 200）；扫描时每个目录首页传 `refresh=true` |
| 文件信息 | `POST /api/fs/get` |
| 建目录 | `POST /api/fs/mkdir` |
| 重命名 | `POST /api/fs/rename` |
| 移动 | `POST /api/fs/move` |
| 删除 | `POST /api/fs/remove` |
| 上传 | `PUT /api/fs/put`，`File-Path` URL 编码，`Overwrite: false` |

实现要点：

- 响应包络 `{code,message,data}`，`code=200` 为成功；映射 401/403/404/409/5xx 到领域错误。
- 上传使用长超时、流式读取本地临时文件；先传 `<name>.tmp-<uuid>`，成功后 `rename` 到最终名。
- `raw_url` 是短期签名地址，不持久化；缓存只存路径与 mtime。
- 写入权限：上传/建目录需 `write + write_content`；重命名/移动/删除需 `write`。
- 只读驱动（STRM/NoUpload）在预检时识别；库标记只读，执行入口拒绝。
- 每端点并发 4；429/5xx 退避；目录列表按 `path + mtime` 缓存。

### 9.7 图片与 NFO

- 图片下载到 `/data/tmp`，校验 Content-Type 与文件头（JPEG/PNG），限制 20 MB；通过后上传/替换。
- 图片 URL 只允许来自已配置的提供方基址（TMDB 图片基址、`lain.bgm.tv`），防止 SSRF。
- NFO 在内存中生成 UTF-8 文本；单块 NFO 为合法 XML；多集 NFO 按 Kodi 约定写多个 `<episodedetails>`。
- 所有外部文本在写入前做 XML 转义。

### 9.8 凭据与密钥

- `SecretCipher` 使用 AES-256-GCM；密文格式 `0x01 | nonce(12) | ciphertext+tag`。
- 密钥来源优先级：`MS_APP_SECRET`（base64url 32 字节）→ `/data/secret.key`（0600）→ 首次启动生成。
- 加密字段：OpenList token/密码、TMDB key/Bearer、Bangumi token。
- 日志与 API 永不明文返回；设置页只显示“已配置”与最后更新时间。

---

## 10. API 实现

### 10.1 包络与分页

```python
class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    data: T | None = None

class PagedData(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int

class ErrorResponse(BaseModel):
    code: int
    message: str
    detail: Any | None = None
```

- 成功：HTTP 200，`{"code":0,"data":...}`。
- 错误：HTTP 4xx/5xx，`{"code":<业务码>,"message":...,"detail":...}`。
- 每个路由声明 `response_model=ApiResponse[...]`，并声明常见错误响应模型；`/api/docs` 必须能看到 data 结构、分页结构、枚举与示例。
- 分页参数 `page`（默认 1）、`page_size`（默认 50，最大 200）。

### 10.2 路由与用例映射

| 路由 | 用例 |
| --- | --- |
| `POST /auth/login` | `AuthService.login` |
| `GET /sources`、`POST /sources` | `SourceService.list/create` |
| `POST /sources/{id}/test` | `SourceService.test_connection` |
| `POST /sources/{id}/preflight` | `SourceService.preflight` |
| `GET /sources/{id}/entries` | `SourceService.browse`（端点沙箱内只读列目录） |
| `GET /fs/entries` | `FilesystemService.browse`（受 `MS_BROWSE_ROOTS` 限制的只读列目录） |
| `POST /libraries` | `LibraryService.create`（根路径重叠校验） |
| `POST /libraries/{id}/scan` | `TaskService.enqueue(scan)` |
| `GET /libraries/{id}/series` | `SeriesQueryService.list` |
| `GET /series/{id}/candidates` | `MatchService.search_candidates`（同步，带缓存） |
| `PATCH /series/{id}/match` | `MatchService.lock_or_clear` |
| `POST /libraries/{id}/plans`（`mode`、可选 `series_ids`） | `TaskService.enqueue_plan` → `PlanService.build` |
| `POST /plans/{id}/confirm` | `PlanService.confirm` |
| `POST /plans/{id}/execute` | `TaskService.enqueue(execute)` |
| `POST /plans/{id}/undo` | `TaskService.enqueue(undo)` |
| `GET /tasks`、`GET /tasks/{id}` | `TaskService.list/get` |
| `GET /events` | SSE |
| `GET/PATCH /settings` | `SettingsService` |

路由处理器保持“薄”：参数校验 → 调用用例 → 包装响应；不写业务规则。

### 10.3 鉴权与 CSRF

- 首次启动：`POST /api/v1/setup` 仅在 `users` 为空时可用；创建管理员后永久关闭。
- 登录：Argon2id 校验；创建服务端会话；设置 `ms_session` HttpOnly、SameSite=Lax、生产环境 Secure。
- CSRF：会话内随机 `csrf_token`；`GET /auth/me` 返回；所有非 GET 请求校验 `X-CSRF-Token`（常量时间比较）。
- 登录限速：进程内滑动窗口（IP + 用户名），默认 5 次/5 分钟，超限 429；写审计事件。
- 关闭鉴权：配置 `MS_AUTH_DISABLED=true` 时跳过会话与 CSRF；启动日志与设置页持续警告。

### 10.4 SSE

- `GET /api/v1/events`，Cookie 鉴权；`text/event-stream`。
- 事件 ID 单调递增；进程内环形缓冲 1000 条。
- 连接携带 `Last-Event-ID`：在缓冲内则补发；否则发送 `event: resync`，前端重新拉取任务/计划状态。
- 心跳 15 秒；进度事件节流 ≥ 500 ms。
- 事件类型：`task.created`、`task.progress`、`task.finished`、`plan.progress`、`plan.finished`、`resync`、`heartbeat`。

### 10.5 OpenAPI 与前端类型

- `/api/docs` Swagger UI；`/openapi.json`。
- 所有响应使用泛型模型 + `Field(examples=...)`；禁止无 schema 的 `dict`。
- 枚举在 schema 中声明；错误响应通过 `responses={400: {"model": ErrorResponse}}` 等声明。
- CI 用 `openapi-typescript` 生成 TS 类型；前后端类型不一致时构建失败。
- 服务端集成测试对 `openapi.json` 做快照，防止响应结构意外变更。

---

### 10.6 P0/P1 契约补齐（2026-11-25）

前端设计文档 §12 列出的 P0/P1 缺口已按以下契约补齐：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/v1/auth/status` | 公开；`setup_required`、`auth_disabled`、`version` |
| POST | `/api/v1/auth/password` | 修改密码；校验当前密码；撤销其他会话 |
| GET | `/api/v1/libraries` | `LibraryOut` 增加 `stats`、`effective_writable`、`read_only_reason` |
| GET | `/api/v1/series/{id}/files` | 媒体文件列表（路径、大小、季集、解析/索引状态） |
| POST/DELETE | `/api/v1/series/{id}/ignore` | 忽略 / 取消忽略；锁定匹配不可忽略 |
| GET | `/api/v1/plans` | 跨库计划分页列表（`library_id`、`status`、分页） |
| GET | `/api/v1/plans/{id}` | 计划条目增加 `series_id`、`series_title` |
| POST | `/api/v1/plans/{id}/retry-failed` | 只重跑 `failed` 条目；`partial`/`failed` 计划可用 |
| GET | `/api/v1/tasks/{id}/logs` | 任务生命周期日志；`after_id`、`limit`（最大 500） |
| POST | `/api/v1/libraries/{id}/templates/preview` | 模板渲染预览、未知变量、空变量、多集提示 |
| POST | `/api/v1/libraries/{id}/exclusions/preview` | 排除规则命中计数与样例（只读） |
| GET/PATCH | `/api/v1/settings` | TMDB / Bangumi 凭据、Base URL、语言、UA、代理；密钥只返回“已配置” |

实现要点：

- **统计**：`series`、`episodes`、`unrecognized`（active 未识别媒体文件）、`review_pending`（`unmatched/low_confidence/matched`，不含 `locked/ignored`）、`missing_files`。
- **只读真值**：`effective_writable = libraries.writable && sources.writable && sources.capabilities.can_write`；`read_only_reason` 优先取源端点 `capabilities.reason` / `last_error`。预检同时更新引用库的 `writable`。
- **任务日志**：新增 `task_logs` 表（迁移 `0002_task_logs`），随任务级联删除；Runner 写入开始 / 结束 / 失败三类生命周期日志。
- **失败重试**：执行任务参数 `only_failed=true`；`ExecuteService.execute` 跳过 `succeeded` 与（仅失败模式下）非 `failed` 条目。
- **设置**：`SettingsRepository` 用 `settings` 表保存覆盖值，秘密字段使用 `SecretCipher` 加密；`ProviderFactory` 按有效配置重建 `TmdbProvider` / `BangumiProvider`，启动时在 `database.initialize()` 后 `reload()`；PATCH 先校验并构建新 Provider，再持久化并注册。
- **预览**：模板预览复用 `choose_template` / `render_template`；排除预览通过 `StorageBackend.list_files` 读取库根下的前 `limit` 个文件，用 `ExclusionRules.explain` 返回首个命中原因。
- **静态资源**：`MS_STATIC_DIR`（默认 `backend/static`）存在 `index.html` 时挂载 `/assets` 并提供 SPA fallback；API、`/healthz`、`/openapi.json` 不被 fallback 覆盖，路径穿越返回 404。
- **类型收紧**：`LibraryExclusions`、`LibraryTemplates`、`PlanSummary`、`PlanSidecars`、`TaskParams`、`TaskCounts`、`TaskResult` 均有 Pydantic 模型；查询参数使用 `Literal` 枚举。`OmitNoneModel` 让这些 JSON 字段在序列化时省略未设置值，保持原有紧凑形状。

---

## 11. 配置、部署与运维

### 11.1 配置项

| 环境变量 | 默认 | 说明 |
| --- | --- | --- |
| `MS_DATA_DIR` | `/data` | 数据目录（DB、密钥、临时文件、备份） |
| `MS_STATIC_DIR` | `backend/static` | 前端构建产物目录；存在 `index.html` 时启用 SPA fallback |
| `MS_DATABASE_URL` | `sqlite:////data/media_scraper.db` | SQLAlchemy URL |
| `MS_APP_SECRET` | 空 | base64url 32 字节；为空则使用/生成 `secret.key` |
| `MS_HOST` / `MS_PORT` | `0.0.0.0` / `8080` | |
| `MS_AUTH_DISABLED` | `false` | 显式关闭鉴权 |
| `MS_LOG_LEVEL` | `INFO` | |
| `MS_TASK_WORKERS` | `4` | 任务线程数 |
| `MS_PARSE_WORKERS` | `min(4, CPU)` | guessit 进程数 |
| `MS_DB_BUSY_TIMEOUT_MS` | `5000` | |
| `MS_BACKUP_DIR` | `/data/backups` | |
| `MS_HTTP_PROXY` / `MS_NO_PROXY` | 空 | 元数据源代理默认值；可被 `/api/v1/settings` 覆盖 |
| `PUID` / `PGID` | `1000` / `1000` | 容器入口切换用户 |

元数据源默认值来自 `MS_TMDB_API_KEY`、`MS_TMDB_BEARER_TOKEN`、`MS_TMDB_BASE_URL`、`MS_TMDB_LANGUAGE`、`MS_TMDB_FALLBACK_LANGUAGE`、`MS_BANGUMI_BASE_URL`、`MS_BANGUMI_USER_AGENT`、`MS_BANGUMI_ACCESS_TOKEN`；运行时可通过 `PATCH /api/v1/settings` 覆盖并立即重建 Provider。

配置在启动时校验并打印脱敏摘要；缺少密钥、数据库不可写、SQLite 版本过低时拒绝启动。

### 11.2 Docker 镜像

多阶段构建：

1. **前端**：Node + pnpm 构建 Vue 静态资源。
2. **SQLite**：下载 SQLite amalgamation 3.54.0，校验 SHA256，编译 `libsqlite3.so` 到 `/opt/sqlite`。
3. **运行时**：`python:3.14.10-slim` + `uv sync --frozen --no-dev`；复制应用与前端产物；设置 `LD_LIBRARY_PATH=/opt/sqlite/lib`；非 root 用户；`tini`；`/data` 卷。

启动流程：

```text
入口脚本
  → 解析 PUID/PGID，修正 /data 权限
  → 断言 sqlite >= 3.51.3
  → alembic upgrade head
  → uvicorn app.main:app --workers 1 --host 0.0.0.0 --port 8080
```

健康检查：`GET /healthz` 返回数据库、迁移版本、worker 心跳、解析池、磁盘可写状态；任一关键项失败返回 503。

### 11.3 日志与审计

- 标准库 `logging` + JSON formatter；字段：`ts, level, event, request_id, task_id, plan_id, endpoint_id, library_id, error_code, duration_ms, message`。
- `contextvars` 传递 request/task 上下文；日志中自动脱敏 token、密码、Cookie、API key。
- `audit_events` 记录：登录成功/失败、设置变更、源端点变更、自动执行、计划执行/撤销、只读库写拒绝。
- 日志轮转交给容器运行时或 `MS_LOG_*` 配置；默认输出 stdout。

### 11.4 备份与恢复

- 停机备份：停止容器后复制 `/data/media_scraper.db`；或使用 `sqlite3 .backup`。
- 在线备份：`VACUUM INTO '/data/backups/media_scraper-<timestamp>.db'`（M4 提供 API/CLI）。
- 恢复：停止容器 → 替换 DB → 启动（自动跑迁移）。
- 密钥文件必须单独备份；丢失后已加密凭据不可恢复。

---

## 12. 安全设计

| 风险 | 控制 |
| --- | --- |
| 路径穿越 | `PathGuard` 双重校验；拒绝 `..`、NUL、越界前缀；本地 `realpath` 校验 |
| 符号链接逃逸 | 不跟随库根之外链接；目标父目录 realpath 校验 |
| SSRF | 端点 URL 仅 http/https；图片只从配置的提供方基址下载；限制重定向与响应体大小 |
| 凭据泄露 | AES-256-GCM；日志/API 脱敏；导出配置不含密钥 |
| 会话劫持 | HttpOnly/SameSite/Secure；登录限速；改密后吊销其他会话 |
| CSRF | 会话内 token + 自定义头 + 常量时间比较 |
| XSS | Provider 文本默认转义；NFO 做 XML 转义；前端不使用 `v-html` 渲染外部文本 |
| 恶意文件 | 只上传本工具生成的 NFO/图片；图片校验 MIME/文件头/大小；不下载视频 |
| 只读库误写 | 预检 + 服务端双重拒绝 + UI 禁用 |
| 自动执行误操作 | 默认关闭；开启需二次确认；审计记录；可撤销 |
| LGPL 合规 | 附带 guessit 许可证与源码获取说明；不修改库源码 |
| 依赖风险 | `uv.lock` 固定；镜像构建校验 SQLite 压缩包 SHA256；定期升级 |

---

## 13. 性能与容量

| 场景 | 目标 | 设计 |
| --- | --- | --- |
| 本地 5 万文件扫描 | ≤ 3 分钟（4 核基准） | 流式遍历 + 200/批 + 4 进程猜解 + 批量 upsert |
| OpenList 5 万文件扫描 | ≤ 15 分钟 | 每页 200、端点并发 4、目录缓存 |
| 解析吞吐 | ≥ 400 文件/秒（4 进程） | 实测 4 worker 约 2.3 ms/文件 |
| 匹配 | 每剧一次搜索 | 剧集级匹配，避免逐文件请求；缓存 1 天 |
| 刮削 | 每剧/季一次详情 | 缓存 7 天；语言回退按需 |
| 计划生成 | 5 万文件 ≤ 30 秒 | 分页读取、索引过滤、模板渲染纯 CPU |
| API 列表 | p95 < 300 ms | 索引 + 分页；不返回大字段列表 |
| SSE | 事件节流 500 ms | 环形缓冲，避免高频写 |
| 数据库 | 单写者 | 写锁 + 短事务 + WAL；批量 `executemany` |

内存与批处理：

- 扫描不保留全量文件列表；按批处理并在批间释放。
- 计划生成用游标分页读取可执行文件。
- 图片流式下载到临时文件，不整张读入内存（校验文件头读前 16 字节）。
- 解析进程池每个任务批 200，避免 IPC 频繁往返。

SQLite 维护：

- `PRAGMA wal_autocheckpoint=1000`；定期在低峰执行 `PRAGMA optimize`。
- 不在请求路径执行 `VACUUM`；备份/维护任务独立。
- `synchronous=NORMAL` 配合已修复的 SQLite 版本；如镜像版本不满足，启动失败而不是降级运行。

---

## 14. 测试与质量门禁

| 层级 | 内容 | 工具 |
| --- | --- | --- |
| 领域单元 | 解析后处理、评分、模板、NFO、路径键、状态机、计划/撤销规则 | pytest |
| 解析 golden | 附录 A 全部用例 + 中文/动漫/多集/异常；版本升级必须全量通过 | pytest |
| 适配器契约 | TMDB / Bangumi / OpenList 请求与响应、错误码、限速、重试 | respx + fixtures |
| 数据库集成 | 临时 SQLite 建库、迁移、约束、并发写、批量 upsert | pytest + sqlite3 |
| API | 包络、分页、错误码、CSRF、会话、OpenAPI 快照 | FastAPI TestClient |
| 故障注入 | 上传失败、429、超时、只读库、磁盘满、进程重启 | monkeypatch / fake storage |
| 架构 | 分层导入规则 | AST 扫描测试 |
| E2E | Docker 启动 → 初始化 → 本地源 → 扫描 → 匹配（mock）→ 计划 → 执行 → 撤销 | compose + 脚本 |
| 性能 | 1 万文件名解析吞吐；5 万索引分页查询 | pytest-benchmark（慢测试标记） |

覆盖率门禁：`domain` ≥ 90%，整体 ≥ 80%。`ruff` lint/format 与 `mypy`（`domain` + `application` 严格）在 CI 阻断。

测试数据：

- 解析 golden 使用 `tests/fixtures/filenames.yaml`，字段：`input`, `parent`, `media_type`, `expected`。
- Provider fixtures 保存真实响应的脱敏样本；OpenList fixtures 覆盖成功、401、403、409、5xx、只读驱动。
- E2E 使用临时目录与 mock provider 服务器，不访问真实 TMDB/Bangumi。

---

## 15. 需求追踪矩阵

| 需求组 | 主要模块 | 主要表/接口 |
| --- | --- | --- |
| FR-A 系统与访问 | `api/v1/auth`, `application/auth_service`, `adapters/secrets` | `users`, `sessions` |
| FR-S 媒体源端点 | `source_service`, `storage.local/openlist`, `workers/preflight` | `source_endpoints` |
| FR-L 媒体库 | `library_service`, `domain/library` | `libraries` |
| FR-SC 扫描 | `scan_service`, `workers/scan`, `parsing/process_pool` | `media_files`, `series` |
| FR-P 解析 | `domain/values/parse_result`, `adapters/parsing/guessit_parser` | `media_files` |
| FR-M 匹配 | `match_service`, `match_scorer`, `providers` | `series`, `provider_cache` |
| FR-SR 刮削 | `scrape_service`, `providers/tmdb/bangumi` | `series`, `seasons`, `episodes`, `provider_cache` |
| FR-PL 计划 | `plan_service`, `plan_builder`, `template_renderer` | `plans`, `plan_items` |
| FR-W 写入 | `execute_service`, `nfo_builder`, `storage`, `images` | `operations` |
| FR-T 任务与历史 | `workers/runner`, `task_service`, `api/sse` | `tasks`, `plans`, `operations` |
| FR-SET 设置 | `api/v1/settings`, `settings` | `settings` |
| FR-UI 页面 | 前端设计文档 | — |
| FR-O 运维 | `main`, `logging`, Docker | `/healthz` |

---

## 16. 实施顺序（M1 后端）

| 阶段 | 交付 | 退出标准 |
| --- | --- | --- |
| 0. 骨架 | `pyproject.toml`、uv.lock、config、logging、health、Dockerfile | 容器启动，`/healthz` 200，SQLite 版本断言通过 |
| 1. 数据库 | schema.sql、Alembic 初始迁移、engine、UoW、仓储基类 | 空库建库；迁移与 schema 一致；约束测试通过 |
| 2. 认证 | setup/login/logout/me、会话、CSRF、限速 | API 测试通过；未登录 401；CSRF 拒绝 |
| 3. 源与库 | 端点 CRUD、连接测试、写入预检、库 CRUD、重叠校验 | 本地/OpenList 假服务通过；只读库标记正确 |
| 4. 扫描与解析 | 扫描任务、目录遍历、guessit 进程池、索引 upsert、缺失标记 | 附录 A 用例全过；1 万文件扫描性能达标 |
| 5. 匹配与刮削 | provider 客户端、缓存、评分、人工锁定、刮削落库 | 契约测试通过；锁定不被覆盖 |
| 6. 计划与执行 | 模板、NFO、计划生成、执行、冲突、部分失败 | 本地完整流程；零覆盖；OpenList 假服务上传 |
| 7. 撤销与任务 | 撤销计划、操作重放、任务中心、SSE | 撤销后哈希一致；断点续跑 |
| 8. 交付 | E2E、Docker、文档、覆盖率门禁 | `docker compose up` 最小闭环；CI 绿 |

---

## 17. 风险与开放问题

| 风险 | 影响 | 应对 |
| --- | --- | --- |
| guessit 升级改变解析结果 | 批量误匹配 | golden 测试固定行为；升级需人工审阅差异 |
| guessit 为 LGPL | 分发合规 | 附带许可证与源码获取说明；不修改源码 |
| 自编译 SQLite 的供应链风险 | 镜像安全 | 固定版本 + SHA256 + 定期升级 |
| `httpx 0.28.1` 未官方声明 3.14 | 运行时兼容 | 契约测试覆盖；CI 在 3.14 跑全量；不采用 1.0 预发布 |
| 2 核设备解析较慢 | 扫描超 3 分钟 | 解析进程数可配；文档标注 4 核基准 |
| OpenList 驱动差异 | 写入失败 | 写入预检；只读库；错误映射 |
| Unicode/大小写路径冲突 | 覆盖风险 | `path_key` 归一化 + 计划期冲突检测 |
| 松散文件无剧集目录 | 剧集级 NFO 位置不明 | 只写单集 NFO 并告警；归档模式创建标准目录 |
| 多集 NFO 兼容性 | Jellyfin/Emby 只认第一集 | 实测后记录；预留“只写第一集”开关 |
| 进程重启时任务中断 | 进度丢失 | 租约过期标记 interrupted；操作幂等重放 |
| 自动执行误操作 | 批量误改 | 默认关闭；二次确认；审计；可撤销 |

开放问题：

1. Bangumi UA 的联系信息由部署者填写；默认占位符时必须阻止保存/测试。
2. 撤销是否需要“预览后确认”的 draft 阶段；当前设计为创建即执行，UI 二次确认。若需要严格预览，增加 `kind=undo` 的 draft → confirm 流程。
3. 多集 NFO 在目标媒体服务器上的实测结果需回填。
4. 动漫多季在 Bangumi 中是独立条目，跨季目录的剧集分组需用真实样本验证。
5. 定时扫描（M4）的调度器选型（APScheduler 或自研 cron）在 M4 前确定。

---

## 附录 A：guessit 行为基线

以下结果由 guessit 4.5.5 + Python 3.14.10 实测；包装层必须把“guessit 输出”转换为“期望结果”。

| 输入 | guessit 关键输出 | 期望结果 / 包装动作 |
| --- | --- | --- |
| `Breaking.Bad.S01E01.1080p.BluRay.x264.mkv` | title=Breaking Bad, S01E01, 1080p, Blu-ray, H.264 | 直接采用 |
| `绝命毒师 第1季 第02集.mp4` | title=绝命毒师, S01E02 | 直接采用 |
| `s01e03.pilot.hdtv.mkv` | title=pilot, S01E03, HDTV | 有目录时用目录标题；`pilot` 作为 episode_title |
| `01.mp4`（目录 `Show/Season 01/`） | title 缺失, S01E01 | 剧名取 Show；季 1 |
| `01-4k.mp4` | S01E01, 2160p | 4k 视为画质，不是区间 |
| `01~4k.mp4` | S01E01, 2160p | 同上 |
| `Show.S01E01-E02.720p.WEB-DL.mkv` | episode=[1,2], 720p, Web | 多集单元 E01-E02 |
| `Show.1x03.mkv` | S01E03 | 直接采用 |
| `[SubsPlease] Anime - 07 [1080p].mkv` | title=Anime, E07, group=SubsPlease | 绝对集号 7 |
| `Anime 第二季 第十二集.mkv` | S02E12 | 中文数字转换 |
| `Show.S00E01.Special.mkv` | S00E01, episode_title=Special | 特别篇 |
| `Show.OVA.01.mkv` | E01, other=Original Animated Video | 季 0 特别篇 |
| `Show.2023.1080p.mkv` | type=movie, title=Show, year=2023 | 电影库正常；电视剧库未识别 |
| `random_video.mp4` | type=movie, title=random video | 电视剧库未识别 |
| `Show/S01/01.mp4` | title=Show, S01E01 | 目录补全 |
| `Show/s01e03.pilot.hdtv.mkv` | title=Show, episode_title=pilot | 目录上下文修正 |
| `Show SP01.mkv` | type=movie, title=SP01 | 前置改写为 S00E01 |
| `Show.第01-02集.mkv` | type=movie, 标题含区间 | 前置改写为 E01-E02 |
| `Show.S01.mkv` | type=episode, 有季无集 | 未识别/季包 |
| `Show.S01E01-E02.E03.mkv` | episode=[1,2,3] | 连续区间，E01-E03 |
| `[Group] Show - 01 [1080p][CHS].mkv` | group=CHS | group 取第一个括号；CHS 为字幕语言 |
| `【字幕组】Show - 01 [1080p].mkv` | title 含全角括号 | 前置把【】转 [] |
| `Show/特别篇/01.mp4` | title=特别篇 | 特别篇目录：标题取上一级，季 0 |

性能基线（10,000 文件，Python 3.14.10，16 核主机）：

| worker 数 | 耗时 | 每文件 |
| --- | --- | --- |
| 1 | 81.5 s | 8.15 ms |
| 2 | 39.2 s | 3.92 ms |
| 4 | 22.7 s | 2.27 ms |
| 8 | 11.7 s | 1.17 ms |

## 附录 B：版本锁定

| 组件 | 版本 | 说明 |
| --- | --- | --- |
| Python | 3.14.10 | 仍在 bugfix 支持期；3.12/3.13 已仅安全修复 |
| FastAPI | 0.165.0 | 使用 `lifespan` |
| Starlette | 1.10.0 | 不使用 `on_event`/旧 TemplateResponse |
| Pydantic | 2.14.4 | |
| pydantic-settings | 2.16.3 | |
| SQLAlchemy | 2.1.9 | 同步 ORM；不需要 `[asyncio]` |
| Alembic | 1.20.1 | |
| Uvicorn | 0.54.0 | 单 worker |
| httpx | 0.28.1 | 同步客户端；3.14 支持未官方声明，测试覆盖 |
| guessit | 4.5.5 | LGPL-3.0-or-later；解析主引擎 |
| rebulk | 6.0.3 | guessit 传递依赖 |
| babelfish | 0.6.1 | guessit 传递依赖 |
| pytest | 9.2.0 | |
| pytest-asyncio | 1.5.0 | 仅 SSE/异步测试 |
| respx | 0.23.1 | |
| ruff | 0.17.6 | |
| mypy | 2.4.1 | |
| uv | 0.12.23 | `uv.lock` 固定全部传递依赖 |
| SQLite | 3.54.0 | 镜像内编译；运行时断言 ≥ 3.51.3 |

其他依赖（由 `uv.lock` 固定）：`argon2-cffi`、`cryptography`、`pytest-cov`。

## 附录 C：JSON 列 schema

| 列 | 结构 |
| --- | --- |
| `source_endpoints.capabilities_json` | `{"can_list": bool, "can_write": bool, "can_upload": bool, "driver": str, "checked_at_ms": int, "reason": str?}` |
| `libraries.exclusions_json` | `{"extensions": [...], "dirs": [...], "keywords": [...], "globs": [...], "min_size_bytes": int}` |
| `libraries.templates_json` | `{"rename_in_place": {"tv": str, "anime": str, "movie": str}, "archive": {...}}` |
| `libraries.write_options_json` | `{"nfo": bool, "images": {"enabled": bool, "poster": bool, "fanart": bool, "season_poster": bool, "thumb": bool}}`；空对象表示全开 |
| `libraries.provider_fallback_json` | `["bangumi", "tmdb"]` |
| `plans.summary_json` | `{"items": int, "rename": int, "archive": int, "skipped": int, "conflicts": int, "bytes": int}` |
| `tasks.params_json` | 按类型：scan `{sub_path?, full?}`；match `{series_ids?}`；execute `{plan_id}` 等 |
| `tasks.counts_json` | `{"done": int, "total": int, "failed": int, "skipped": int}` |
| `tasks.result_json` | `{"task_id": int, "summary": {...}}` |
| `plan_items.sidecar_json` | `{"series_nfo": bool, "season_nfo": bool, "episode_nfo": bool, "images": [{"kind": "poster / fanart / season_poster / thumb", "url": str, "dst": str}]}` |
| `settings.value_json` | 按 key 定义；加密时 `{"v":1,"alg":"AES-256-GCM","nonce":"...","ct":"..."}` |
| `audit_events.detail_json` | 事件相关字段；禁止写入密钥或密码 |

## 附录 D：错误码与异常映射

| 领域异常 | 业务码 | HTTP |
| --- | --- | --- |
| `ValidationError` | 40001 | 400 |
| `AuthenticationError` | 40101 | 401 |
| `PermissionDenied` / `ReadOnlyLibrary` | 40301 | 403 |
| `NotFound` | 40401 | 404 |
| `Conflict` / `TargetExists` | 40901 | 409 |
| `LibraryRootOverlap` | 40902 | 409 |
| `ProviderError` | 42201 | 422 |
| `RateLimited` | 42901 | 429 |
| `InternalError` | 50001 | 500 |
| `StorageError` | 50002 | 502 |

异常处理器将领域异常映射为 `ErrorResponse`；未捕获异常记录 `error_id` 并返回 50001，不泄露堆栈。
