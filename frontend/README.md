# 前端（阶段 4）

媒体库整理与刮削工具的 Vue 3 前端。阶段 0 交付应用骨架、暗房设计 token、AppShell、会话启动、初始化与登录；阶段 1 交付媒体源端点与媒体库（列表、三步向导、详情概览、写入预检与删除保护）；阶段 2 交付扫描入口、任务中心、SSE 实时进度与断线轮询回退、全局活动条，以及真实仪表盘的工作队列与媒体库书架；阶段 3 交付审核工作台（队列筛选、候选搜索、锁定 / 清除 / 刮削、文件列表、键盘与移动端切换、串行批量处理与整库自动匹配）；阶段 4 交付执行计划（生成、列表、变更账本、确认、执行、失败条目重试与撤销，只读媒体库禁用写入动作）。设置页面在阶段 5 加入。

## 依赖

- Node ≥ 22.12
- pnpm 12
- 后端使用 `uv`（Python 3.14）

## 开发

先启动后端（默认 8080）：

```bash
cd backend
uv run uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8080
```

再启动前端（默认 5173，已代理 `/api` 与 `/healthz`）：

```bash
cd frontend
pnpm install
pnpm dev
```

首次打开会跳转 `/setup` 创建管理员；之后从 `/login` 登录。开发环境的 `/dev/tokens` 展示色板、排版、间距与组件状态，生产构建不会注册该路由。媒体源在 `/sources` 管理，媒体库在 `/libraries` 管理；新建媒体库使用 `/libraries/new` 的三步向导。媒体库详情提供“开始扫描”（增量 / 全量 / 子目录），扫描任务与操作记录在 `/tasks` 查看；顶栏活动条实时显示运行中 / 失败任务，SSE 断开时自动降级为 5 秒轮询。仪表盘展示工作队列与媒体库书架。

审核入口是 `/review`（选择媒体库）和 `/libraries/:id/review`（三栏工作台）。队列支持未匹配 / 低置信度 / 已匹配 / 已锁定 / 已忽略筛选、搜索与分页；详情提供解析 / 匹配信息、季集与真实文件列表；候选区支持关键词搜索、手动输入 ID、锁定 / 清除 / 刮削。键盘 `J/K` 移动、`Enter` 打开详情、`L` 锁定首选候选、`S` 刮削、`/` 聚焦搜索、`Esc` 关闭抽屉 / 返回队列。`<960px` 时队列与详情切换，候选在抽屉中打开。批量“锁定并刮削”是前端串行队列（最多 20 项，可停止），整库自动匹配通过确认弹窗发起任务。

执行计划入口是 `/plans`（按媒体库筛选）和 `/plans/:id`（变更账本）。库详情可生成计划（原地重命名 / 整理归档），生成任务完成后自动跳到计划详情；草稿需展开确认面板并勾选“我已逐条查看变更”后才能确认，确认后才出现执行按钮。执行、失败条目重试与撤销都返回任务，进度来自任务中心 SSE / 轮询；撤销只删除本工具新建的 NFO / 图片 / 空目录。只读媒体库可以生成、确认与查看计划，但执行、重试、撤销禁用并显示原因；导航“执行计划”显示草稿 + 失败计数。

## 端到端测试

E2E 使用 Playwright，自动拉起 mock TMDB（5246）、mock OpenList（5244 可写 / 5245 只读）、使用临时数据目录与媒体目录的后端（8080）和 Vite（5173）：

```bash
cd frontend
pnpm exec playwright install chromium   # 首次
pnpm e2e
```

`tests/e2e/` 下的 `mock-openlist.mjs`、`mock-tmdb.mjs` 与 `prepare.mjs` 由 `playwright.config.ts` 的 `webServer` 管理；后端通过 `MS_TMDB_*` 环境变量指向 mock TMDB，不访问真实元数据源；临时数据写入 `tests/e2e/.tmp/`（已忽略）。流程覆盖：首次初始化、本地源自动测试与写入预检、可写 / 只读 OpenList 源、媒体库向导与只读媒体库、根路径冲突、被引用媒体源的删除保护、扫描 → 任务中心 → 任务详情与操作记录、审核入口 → 整库自动匹配 → 串行批量锁定并刮削 → 候选搜索与文件列表、执行计划生成 → 确认 → 执行 → 撤销的完整闭环、SSE 断线提示与恢复，以及 375px 下资产页、任务页、审核队列 / 详情与计划账本无横向滚动。

## OpenAPI 类型

前端类型与请求客户端由后端 OpenAPI 生成：

```bash
cd frontend
pnpm openapi          # 调用 ../backend 的 uv，生成 openapi.json 与 src/api/schema.d.ts
pnpm check:openapi    # 重新生成并检查是否有未提交的漂移
```

## 质量门禁

```bash
cd frontend
pnpm typecheck
pnpm lint
pnpm format:check
pnpm test:coverage
pnpm build
pnpm check:bundle
pnpm e2e
```

`check:bundle` 读取 `dist/.vite/manifest.json`，统计入口实际加载的 JS 的 gzip 体积，预算 250KB。

## 生产验证

```bash
cd frontend
pnpm build
cd ../backend
MS_STATIC_DIR="$PWD/../frontend/dist" uv run uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8080
```

后端在 `MS_STATIC_DIR` 下发现 `index.html` 后托管 `/assets/*`，并对非 API 路径回退到 `index.html`。

## 阶段 0–4 范围

阶段 0：Vite + Vue 3 + TypeScript 脚手架、设计 token、UI 状态（主题 / 密度 / 侧栏）、i18n、OpenAPI 客户端、会话 Store、路由守卫与安全回跳、登录 / 初始化、AppShell 与导航、token 展示页。

阶段 1：媒体源端点 CRUD、连接测试与写入预检、被引用媒体源的删除保护；媒体库列表、三步创建向导、详情概览与最近任务 / 计划、元数据编辑与删除；资产导航分组；Playwright E2E 与 mock OpenList。

阶段 2：媒体库扫描入口（增量 / 全量 / 子目录）、任务中心（筛选、分页、取消、重试、操作记录）、SSE 实时进度与断线轮询回退、全局活动条与导航任务计数、仪表盘工作队列与媒体库书架。

阶段 3：审核工作台（状态筛选与计数、搜索、分页、URL 恢复）、候选搜索与手动 ID、锁定 / 清除 / 刮削、忽略 / 取消忽略、季集与真实文件列表、`J/K/Enter/L/S` 键盘、移动端队列 / 详情切换、串行批量「锁定并刮削」、整库自动匹配、导航待审核计数；E2E 增加 mock TMDB。

阶段 4：执行计划（生成任务与自动跳转、按库列表与状态 / 分页筛选、BEFORE / AFTER 变更账本与状态 / 动作 / 剧集筛选、草稿确认臂、执行、失败条目重试、撤销、执行中任务进度 / 查看 / 取消）、只读媒体库禁用写入、库详情 / 审核详情 / 仪表盘 / 任务中心的计划入口、导航计划计数；E2E 增加生成 → 确认 → 执行 → 撤销闭环。

后续阶段：设置与完整 a11y / 视觉基线（阶段 5）。
