# 前端（阶段 1）

媒体库整理与刮削工具的 Vue 3 前端。阶段 0 交付应用骨架、暗房设计 token、AppShell、会话启动、初始化与登录；阶段 1 交付媒体源端点与媒体库（列表、三步向导、详情概览、写入预检与删除保护）。审核、计划、任务与设置页面在后续阶段加入。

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

首次打开会跳转 `/setup` 创建管理员；之后从 `/login` 登录。开发环境的 `/dev/tokens` 展示色板、排版、间距与组件状态，生产构建不会注册该路由。媒体源在 `/sources` 管理，媒体库在 `/libraries` 管理；新建媒体库使用 `/libraries/new` 的三步向导。

## 端到端测试

E2E 使用 Playwright，自动拉起 mock OpenList（5244 可写 / 5245 只读）、使用临时数据目录与媒体目录的后端（8080）和 Vite（5173）：

```bash
cd frontend
pnpm exec playwright install chromium   # 首次
pnpm e2e
```

`tests/e2e/` 下的 `mock-openlist.mjs` 与 `prepare.mjs` 由 `playwright.config.ts` 的 `webServer` 管理；临时数据写入 `tests/e2e/.tmp/`（已忽略）。流程覆盖：首次初始化、本地源自动测试与写入预检、可写 / 只读 OpenList 源、媒体库向导与只读媒体库、根路径冲突、被引用媒体源的删除保护、375px 无横向滚动。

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

## 阶段 0–1 范围

阶段 0：Vite + Vue 3 + TypeScript 脚手架、设计 token、UI 状态（主题 / 密度 / 侧栏）、i18n、OpenAPI 客户端、会话 Store、路由守卫与安全回跳、登录 / 初始化、AppShell 与导航、token 展示页。

阶段 1：媒体源端点 CRUD、连接测试与写入预检、被引用媒体源的删除保护；媒体库列表、三步创建向导、详情概览与最近任务 / 计划、元数据编辑与删除；资产导航分组；Playwright E2E 与 mock OpenList。

后续阶段：扫描与任务中心（阶段 2）、审核工作台（阶段 3）、执行计划与撤销（阶段 4）、设置与完整 a11y / 视觉基线（阶段 5）。
