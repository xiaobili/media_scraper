# 前端（阶段 0）

媒体库整理与刮削工具的 Vue 3 前端。本阶段交付应用骨架、暗房设计 token、AppShell、会话启动、初始化与登录；媒体源、媒体库、审核、计划、任务与设置页面在后续阶段加入。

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

首次打开会跳转 `/setup` 创建管理员；之后从 `/login` 登录。开发环境的 `/dev/tokens` 展示色板、排版、间距与组件状态，生产构建不会注册该路由。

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

## 阶段 0 范围

已完成：Vite + Vue 3 + TypeScript 脚手架、设计 token、UI 状态（主题 / 密度 / 侧栏）、i18n、OpenAPI 客户端、会话 Store、路由守卫与安全回跳、登录 / 初始化、AppShell 与导航、token 展示页。

后续阶段：媒体源与媒体库（阶段 1）、扫描与任务中心（阶段 2）、审核工作台（阶段 3）、执行计划与撤销（阶段 4）、设置与完整 a11y / 视觉基线（阶段 5）。
