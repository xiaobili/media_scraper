# 前端阶段 0：脚手架、设计系统与会话 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付一个可运行、可测试的前端骨架：Vite + Vue 3 + TypeScript 应用、暗房设计 token、AppShell、从 OpenAPI 生成的类型客户端、会话启动与初始化 / 登录闭环。

**Architecture:** 同源单页应用。后端继续提供 `/openapi.json`、`/api/v1/*` 与静态资源；前端开发期用 Vite 代理，生产构建产物由后端 `MS_STATIC_DIR` 托管。Vue Router 使用 history 模式；Pinia 只存会话、UI 与上下文；TanStack Query 从阶段 1 起承载服务端列表，阶段 0 先完成客户端与重试策略；所有 API 响应经统一 `{code,data}` 解包与业务错误映射。

**Tech Stack:** Vue 3.5.46、Vue Router 5.5.1、Pinia 4.1.0、@tanstack/vue-query 5.108.4、openapi-fetch 0.17.0、vue-i18n 11.4.23、Vite 8.3.8、TypeScript 5.9.3、Vitest 5.1.2、Vue Test Utils 2.6.0、ESLint 10、Prettier 3。

**Spec:** [`docs/frontend-design.md`](../../frontend-design.md) v1.0（已批准，含 §13 D1–D8）；本计划只覆盖 §11 的**阶段 0**。阶段 1–5 各自另写计划。

---

## 全局约束

- Node ≥ 22.12（本机 26.12）；pnpm 12.15；提交 `pnpm-lock.yaml`，CI 使用 frozen lockfile。
- 同源部署：`credentials: "same-origin"`；CSRF Token 只放内存，不写 localStorage。
- 所有业务接口路径以 `/api/v1/` 开头；成功响应 `{code:0,data}`，错误响应 `{code,message,detail}`。
- 使用 `<script setup lang="ts">`；TypeScript `strict`；应用代码不使用 `any`；`as` 断言只出现在 `src/api/normalize.ts`。
- 不使用视觉 UI 组件库；阶段 0 只用自建基础组件与 Lucide 图标，不用 emoji。
- 所有用户可见文案走 `vue-i18n` 的 `zh-CN` key；术语按 [`GLOSSARY.md`](../../../GLOSSARY.md)；不使用感叹号；空状态邀请动作。
- 设计 token 按 spec §4.3–§4.5；深色为默认，浅色覆盖；圆角 ≤ 4px；无柔和投影、无渐变、无玻璃模糊。
- WCAG 2.1 AA：可见焦点、跳过导航、语义标签、表单 label、`prefers-reduced-motion`。
- 首屏 JS（gzip）< 250KB；路由级代码分割。
- TDD：每个任务先写失败测试，再实现；`src/domain` 覆盖率最终 ≥ 90%，整体 ≥ 80%。

### 与 spec 的实现取舍（需评审）

1. **API 客户端不设 `baseUrl: "/api/v1"`**：生成的 `paths` key 是完整路径（`/api/v1/auth/me`），省略 `baseUrl` 才能保持 openapi-fetch 的路径类型安全。
2. **字体改用 Fontsource 变量包**：`Archivo Variable`、`IBM Plex Sans Variable`、`Noto Sans SC Variable`，`IBM Plex Mono` 用 400/500 静态字重。避免 Google Fonts 运行时依赖；token 的 family 名称随包名调整。
3. **浅色 token 做 AA 修正**：spec 的浅色 `--accent: #A9671F`、`--success: #4E7A3C`、`--danger: #B24B3E` 在 `--bg` 上分别为 3.76 / 4.19 / 4.40，达不到 4.5。本计划改为 `#9C5B16` / `#467033` / `#A8432F`；深色 token 不变。`--accent` 只作按钮底色与当前导航底色，不用作小号正文颜色。
4. **阶段 0 导航只列已实现页面**：完整六项导航随阶段 1–5 逐步加入，避免死链。阶段 0 只有“工作 / 仪表盘”。
5. **登录页不再放“首次使用？初始化”入口**：`GET /auth/status` 已能判定 `setup_required`，路由守卫直接把用户送到 `/setup`；`/setup` 在已初始化时返回 `/login?initialized=1`。
6. **429 冷却按后端默认 300 秒**：后端没有 `Retry-After`，前端用 `login_window_seconds` 的默认值；文案不显示剩余尝试次数。
7. **Zod、Reka UI、Playwright 不在阶段 0 引入**：Zod 随阶段 1 的领域 schema 引入；Reka UI 随第一次需要 Dialog / Drawer 时引入；Playwright 在阶段 1 计划中建立首个 E2E。

## Review Focus

以下五类是 spec 暗示、但很容易在阶段 0 被漏掉或做错的输入；每条都在对应任务的测试里钉住。

1. **returnTo 开放重定向**：`https://evil.example`、`//evil.example`、`/\evil.example`、`/login` 都不能被当成站内回跳；`safeReturnTo` 必须回退到 `/`。测试在 Task 7。
2. **会话中途 401 的重复跳转**：多个并发请求同时收到 401 时只跳转一次；`/auth/me` 启动阶段的 401 不能触发“会话过期”跳转。测试在 Task 6 与 Task 7。
3. **刷新后 CSRF 为空**：CSRF 只在内存，刷新后必须先完成 `/auth/me` 再允许写请求；写请求在 token 为空时不带空头。测试在 Task 5 与 Task 6。
4. **`auth_disabled` 部署**：`/auth/me` 会返回 `id=0` 的 `admin` 与空 CSRF；应用应直接进入，不显示登录 / 初始化。测试在 Task 6。
5. **首次启动后端不可达**：`/auth/me` 的网络错误不能被当成“未登录”送去登录页；应进入可重试的不可用页。测试在 Task 6 与 Task 7。

---

## 文件结构

```text
frontend/
├── index.html
├── package.json
├── pnpm-lock.yaml
├── vite.config.ts
├── tsconfig.json
├── eslint.config.js
├── .prettierrc.json
├── openapi.json                     # 从后端生成，提交
├── scripts/
│   ├── generate-openapi.mjs
│   └── check-bundle-budget.mjs
├── src/
│   ├── main.ts
│   ├── App.vue
│   ├── env.d.ts
│   ├── navigation.ts
│   ├── api/
│   │   ├── client.ts                # openapi-fetch + CSRF + 401 回调
│   │   ├── normalize.ts             # 解包、AppError、网络错误
│   │   ├── auth.ts
│   │   ├── query-client.ts
│   │   └── schema.d.ts              # 生成，不手改
│   ├── i18n/
│   │   ├── index.ts
│   │   ├── zh-CN.json
│   │   └── errors.ts
│   ├── router/
│   │   ├── index.ts
│   │   ├── guards.ts
│   │   └── return-to.ts
│   ├── stores/
│   │   ├── session.ts
│   │   └── ui.ts
│   ├── components/
│   │   ├── base/
│   │   │   ├── AppButton.vue
│   │   │   ├── AppInput.vue
│   │   │   ├── Banner.vue
│   │   │   └── Field.vue
│   │   └── shell/
│   │       ├── AppShell.vue
│   │       ├── SidebarNav.vue
│   │       ├── TopStrip.vue
│   │       ├── ActivityPill.vue
│   │       └── UserMenu.vue
│   ├── pages/
│   │   ├── LoginPage.vue
│   │   ├── SetupPage.vue
│   │   ├── DashboardPage.vue
│   │   ├── UnavailablePage.vue
│   │   └── DevTokensPage.vue
│   └── styles/
│       ├── tokens.css
│       └── base.css
└── tests/
    ├── setup.ts
    ├── unit/
    └── component/
```

---

### Task 1：工程脚手架、设计 token 与对比度测试

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/pnpm-lock.yaml`（`pnpm install` 生成）
- Create: `frontend/vite.config.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/index.html`
- Create: `frontend/eslint.config.js`
- Create: `frontend/.prettierrc.json`
- Create: `frontend/src/env.d.ts`
- Create: `frontend/src/main.ts`
- Create: `frontend/src/App.vue`
- Create: `frontend/src/styles/tokens.css`
- Create: `frontend/src/styles/base.css`
- Create: `frontend/tests/setup.ts`
- Test: `frontend/tests/unit/tokens.spec.ts`
- Modify: `.gitignore`

**Interfaces:**
- Produces: 全局 CSS 变量（`--bg`、`--surface-1`、`--surface-2`、`--line`、`--text`、`--text-muted`、`--accent`、`--accent-ink`、`--info`、`--success`、`--warning`、`--danger`、字体与间距尺度）；`App.vue` 根组件；`tests/setup.ts` 的 `installMatchMedia(prefersDark?: boolean)`。

- [ ] **Step 1: 创建 `frontend/package.json`**

```json
{
  "name": "media-scraper-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "packageManager": "pnpm@12.15.0",
  "engines": { "node": ">=22.12" },
  "scripts": {
    "dev": "vite",
    "build": "pnpm typecheck && vite build",
    "preview": "vite preview",
    "typecheck": "vue-tsc --noEmit",
    "lint": "eslint .",
    "format": "prettier --write .",
    "format:check": "prettier --check .",
    "test": "vitest run",
    "test:watch": "vitest",
    "test:coverage": "vitest run --coverage",
    "openapi:fetch": "node scripts/generate-openapi.mjs",
    "openapi:types": "openapi-typescript openapi.json -o src/api/schema.d.ts",
    "openapi": "pnpm openapi:fetch && pnpm openapi:types",
    "check:openapi": "pnpm openapi && git diff --exit-code -- openapi.json src/api/schema.d.ts",
    "check:bundle": "node scripts/check-bundle-budget.mjs"
  },
  "dependencies": {
    "@fontsource-variable/archivo": "5.3.0",
    "@fontsource-variable/ibm-plex-sans": "5.3.0",
    "@fontsource-variable/noto-sans-sc": "5.3.1",
    "@fontsource/ibm-plex-mono": "5.3.0",
    "@tanstack/vue-query": "5.108.4",
    "@vue/devtools-api": "8.2.1",
    "lucide-vue-next": "1.0.0",
    "openapi-fetch": "0.17.0",
    "pinia": "4.1.0",
    "vue": "3.5.46",
    "vue-i18n": "11.4.23",
    "vue-router": "5.5.1"
  },
  "devDependencies": {
    "@eslint/js": "10.0.1",
    "@types/node": "26.6.10",
    "@vitejs/plugin-vue": "6.0.11",
    "@vitest/coverage-v8": "5.1.2",
    "@vue/test-utils": "2.6.0",
    "@vue/tsconfig": "0.9.1",
    "eslint": "10.15.0",
    "eslint-config-prettier": "10.1.8",
    "eslint-plugin-vue": "10.12.1",
    "jsdom": "31.0.1",
    "openapi-typescript": "7.13.0",
    "prettier": "3.10.1",
    "typescript": "5.9.3",
    "typescript-eslint": "8.74.0",
    "vite": "8.3.8",
    "vitest": "5.1.2",
    "vue-eslint-parser": "10.4.2",
    "vue-tsc": "3.3.14"
  }
}
```

- [ ] **Step 2: 安装依赖**

在仓库根 `.gitignore` 的 “Node / frontend” 段追加 `frontend/coverage/`。

Run: `cd frontend && pnpm install`
Expected: 生成 `frontend/pnpm-lock.yaml`，无 peer dependency 错误。

- [ ] **Step 3: 创建构建与检查配置**

`frontend/vite.config.ts`：

```ts
import { fileURLToPath, URL } from "node:url";
import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8080", changeOrigin: false },
      "/healthz": { target: "http://127.0.0.1:8080", changeOrigin: false },
    },
  },
  build: { outDir: "dist", sourcemap: false, manifest: true },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.spec.ts"],
    coverage: {
      provider: "v8",
      reporter: ["text", "html"],
      include: ["src/**/*.{ts,vue}"],
      exclude: ["src/main.ts", "src/api/schema.d.ts"],
      thresholds: { lines: 80, functions: 80, branches: 70, statements: 80 },
    },
  },
});
```

`frontend/tsconfig.json`：

```json
{
  "extends": "@vue/tsconfig/tsconfig.dom.json",
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "noImplicitOverride": true,
    "verbatimModuleSyntax": true,
    "baseUrl": ".",
    "paths": { "@/*": ["src/*"] },
    "types": ["vite/client", "node"]
  },
  "include": ["src/**/*.ts", "src/**/*.d.ts", "src/**/*.vue", "tests/**/*.ts", "vite.config.ts"],
  "exclude": ["dist", "node_modules"]
}
```

`frontend/eslint.config.js`：

```js
import js from "@eslint/js";
import prettier from "eslint-config-prettier";
import pluginVue from "eslint-plugin-vue";
import tseslint from "typescript-eslint";
import vueParser from "vue-eslint-parser";

export default tseslint.config(
  { ignores: ["dist/**", "coverage/**", "node_modules/**", "src/api/schema.d.ts"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  ...pluginVue.configs["flat/recommended"],
  {
    files: ["**/*.vue"],
    languageOptions: {
      parser: vueParser,
      parserOptions: {
        parser: tseslint.parser,
        extraFileExtensions: [".vue"],
        sourceType: "module",
      },
    },
  },
  {
    rules: {
      "vue/multi-word-component-names": "off",
      "@typescript-eslint/consistent-type-imports": "error",
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
    },
  },
  prettier,
);
```

`frontend/.prettierrc.json`：

```json
{
  "semi": true,
  "singleQuote": false,
  "printWidth": 100,
  "trailingComma": "all"
}
```

`frontend/index.html`：

```html
<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <meta name="color-scheme" content="dark light" />
    <title>媒体库整理与刮削</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
```

`frontend/src/env.d.ts`：

```ts
/// <reference types="vite/client" />
```

`frontend/src/App.vue`（阶段 0 最小根组件，Task 9 之前保持空白）：

```vue
<template>
  <div class="app-root" />
</template>
```

`frontend/src/main.ts`（先只挂载与应用字体、样式）：

```ts
import "@fontsource-variable/archivo";
import "@fontsource-variable/ibm-plex-sans";
import "@fontsource-variable/noto-sans-sc";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import { createApp } from "vue";
import App from "./App.vue";
import "./styles/tokens.css";
import "./styles/base.css";

createApp(App).mount("#app");
```

- [ ] **Step 4: 创建测试环境**

`frontend/tests/setup.ts`：

```ts
import { afterEach, beforeEach, vi } from "vitest";

export function installMatchMedia(prefersDark = true): void {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: query.includes("dark") ? prefersDark : false,
    media: query,
    onchange: null,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    addListener: vi.fn(),
    removeListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

beforeEach(() => {
  localStorage.clear();
  installMatchMedia(true);
  document.documentElement.removeAttribute("data-theme");
  document.documentElement.removeAttribute("data-density");
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});
```

- [ ] **Step 5: 写失败的 token 测试**

`frontend/tests/unit/tokens.spec.ts`：

```ts
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const css = readFileSync(
  fileURLToPath(new URL("../../src/styles/tokens.css", import.meta.url)),
  "utf8",
);

type Tokens = Record<string, string>;

function parseBlock(selectorPart: string): Tokens {
  const blocks = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)];
  const block = blocks.find(([, selector]) => selector.includes(selectorPart));
  if (!block) throw new Error(`missing token block: ${selectorPart}`);
  const tokens: Tokens = {};
  for (const declaration of block[2].split(";")) {
    const index = declaration.indexOf(":");
    if (index === -1) continue;
    const name = declaration.slice(0, index).trim();
    const value = declaration.slice(index + 1).trim();
    if (name.startsWith("--")) tokens[name] = value;
  }
  return tokens;
}

function luminance(hex: string): number {
  const value = hex.replace("#", "");
  const channels = [0, 2, 4].map((offset) => Number.parseInt(value.slice(offset, offset + 2), 16) / 255);
  const linear = channels.map((channel) =>
    channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * linear[0]! + 0.7152 * linear[1]! + 0.0722 * linear[2]!;
}

function contrast(foreground: string, background: string): number {
  const a = luminance(foreground);
  const b = luminance(background);
  const [high, low] = a > b ? [a, b] : [b, a];
  return (high + 0.05) / (low + 0.05);
}

const REQUIRED = [
  "--bg",
  "--surface-1",
  "--surface-2",
  "--line",
  "--text",
  "--text-muted",
  "--accent",
  "--accent-ink",
  "--info",
  "--success",
  "--warning",
  "--danger",
] as const;

const dark = parseBlock(":root");
const light = parseBlock('[data-theme="light"]');

describe.each([
  ["dark", dark],
  ["light", light],
])("%s tokens", (_name, tokens) => {
  it("defines every required color token as a hex value", () => {
    for (const token of REQUIRED) {
      expect(tokens[token], token).toMatch(/^#[0-9a-f]{6}$/i);
    }
  });

  it("keeps body and secondary text at WCAG AA on every surface", () => {
    for (const surface of ["--bg", "--surface-1", "--surface-2"]) {
      expect(contrast(tokens["--text"]!, tokens[surface]!), `--text on ${surface}`).toBeGreaterThanOrEqual(4.5);
      expect(
        contrast(tokens["--text-muted"]!, tokens[surface]!),
        `--text-muted on ${surface}`,
      ).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("keeps action and status colors at WCAG AA", () => {
    for (const token of ["--info", "--success", "--warning", "--danger"]) {
      expect(contrast(tokens[token]!, tokens["--bg"]!), `${token} on --bg`).toBeGreaterThanOrEqual(4.5);
    }
    expect(
      contrast(tokens["--accent-ink"]!, tokens["--accent"]!),
      "--accent-ink on --accent",
    ).toBeGreaterThanOrEqual(4.5);
  });
});
```

- [ ] **Step 6: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/tokens.spec.ts`
Expected: FAIL，错误信息包含 `missing token block` 或 `ENOENT`。

- [ ] **Step 7: 写 `tokens.css` 与 `base.css`**

`frontend/src/styles/tokens.css`（浅色 accent / success / danger 已按 AA 修正，其余按 spec §4.3–§4.5）：

```css
:root,
[data-theme="dark"] {
  --bg: #0e1715;
  --surface-1: #142220;
  --surface-2: #1a2b27;
  --surface-3: #213530;
  --line: #2c423c;
  --line-strong: #3b564e;
  --text: #e8e3d5;
  --text-muted: #a3b0a9;
  --text-faint: #74847c;
  --accent: #e2a24c;
  --accent-hover: #f0b865;
  --accent-ink: #1a1206;
  --info: #6fc7c3;
  --success: #8bb56f;
  --warning: #d99a3e;
  --danger: #d96a5b;
  --danger-hover: #e58376;
  --focus: #f2c879;
  --overlay: rgb(6 12 11 / 72%);
  --sprocket: #2a3d38;
  --selection: rgb(226 162 76 / 24%);

  --font-display: "Archivo Variable", "Noto Sans SC Variable", sans-serif;
  --font-body: "IBM Plex Sans Variable", "Noto Sans SC Variable", "Microsoft YaHei", sans-serif;
  --font-mono: "IBM Plex Mono", "Sarasa Mono SC", "Noto Sans Mono CJK SC", monospace;

  --text-2xs: 11px;
  --leading-2xs: 1.35;
  --text-xs: 12px;
  --leading-xs: 1.4;
  --text-sm: 13px;
  --leading-sm: 1.45;
  --text-base: 14px;
  --leading-base: 1.5;
  --text-md: 16px;
  --leading-md: 1.5;
  --text-lg: 20px;
  --leading-lg: 1.3;
  --text-xl: 25px;
  --leading-xl: 1.2;
  --text-2xl: 32px;
  --leading-2xl: 1.15;
  --text-3xl: 40px;
  --leading-3xl: 1.1;

  --weight-regular: 400;
  --weight-medium: 500;
  --weight-semibold: 600;
  --weight-bold: 700;
  --tracking-display: -0.02em;
  --tracking-mono: 0;

  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
  --space-7: 48px;
  --space-8: 64px;

  --radius-0: 0;
  --radius-1: 2px;
  --radius-2: 4px;

  --row-compact: 32px;
  --row-default: 36px;
  --control: 32px;
  --control-lg: 36px;

  --sidebar-w: 232px;
  --sidebar-collapsed: 64px;
  --topstrip-h: 48px;
  --content-max: 1600px;
  --gutter: 24px;

  color-scheme: dark;
}

[data-theme="light"] {
  --bg: #e9ebe4;
  --surface-1: #f4f5ef;
  --surface-2: #ffffff;
  --surface-3: #dfe3da;
  --line: #c9d0c6;
  --line-strong: #aab5ac;
  --text: #17211e;
  --text-muted: #55635d;
  --text-faint: #7c8a83;
  --accent: #9c5b16;
  --accent-hover: #8a5318;
  --accent-ink: #fff8ea;
  --info: #2f6f6a;
  --success: #467033;
  --warning: #8a5a12;
  --danger: #a8432f;
  --danger-hover: #8e3a2f;
  --focus: #8a5318;
  --overlay: rgb(23 33 30 / 48%);
  --sprocket: #c2c9bf;
  --selection: rgb(156 91 22 / 18%);

  color-scheme: light;
}

[data-density="compact"] {
  --row-compact: 28px;
  --row-default: 32px;
}

[data-density="comfortable"] {
  --row-compact: 36px;
  --row-default: 40px;
}
```

`frontend/src/styles/base.css`：

```css
*,
*::before,
*::after {
  box-sizing: border-box;
}

html,
body,
#app,
.app-root {
  min-height: 100%;
}

body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-body);
  font-size: var(--text-base);
  line-height: var(--leading-base);
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
}

h1,
h2,
h3,
h4,
h5,
h6 {
  margin: 0;
  font-family: var(--font-display);
  letter-spacing: var(--tracking-display);
  line-height: 1.15;
}

p {
  margin: 0;
}

a {
  color: var(--info);
  text-underline-offset: 2px;
}

button,
input,
select,
textarea {
  font: inherit;
  color: inherit;
}

:focus-visible {
  outline: 2px solid var(--focus);
  outline-offset: 2px;
}

::selection {
  background: var(--selection);
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

- [ ] **Step 8: 运行 token 测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/tokens.spec.ts`
Expected: PASS，3 tests × 2 themes 全部通过。

- [ ] **Step 9: 运行类型检查、Lint 与构建**

Run: `cd frontend && pnpm typecheck && pnpm lint && pnpm format:check && pnpm build`
Expected: 四条命令均以 0 退出；`dist/index.html` 存在。若 `format:check` 失败，先运行 `pnpm format`，再重跑本步。

- [ ] **Step 10: 提交**

```bash
git add frontend .gitignore
git commit -m "feat(frontend): scaffold Vite app with darkroom design tokens

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2：UI 状态（主题、密度、侧栏）与根组件

**Files:**
- Create: `frontend/src/stores/ui.ts`
- Create: `frontend/tests/unit/ui-store.spec.ts`
- Modify: `frontend/src/main.ts`
- Modify: `frontend/src/App.vue`

**Interfaces:**
- Consumes: `tests/setup.ts` 的 `installMatchMedia`。
- Produces:
  - `type ThemePreference = "system" | "dark" | "light"`；
  - `type ResolvedTheme = "dark" | "light"`；
  - `type Density = "compact" | "comfortable"`；
  - `resolveTheme(preference: ThemePreference, systemPrefersDark: boolean): ResolvedTheme`；
  - `useUiStore()` 返回 `{ themePreference, density, sidebarCollapsed, resolvedTheme, init, setTheme, setDensity, toggleSidebar }`。

- [ ] **Step 1: 写失败测试**

`frontend/tests/unit/ui-store.spec.ts`：

```ts
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { resolveTheme, useUiStore } from "@/stores/ui";
import { installMatchMedia } from "../setup";

describe("resolveTheme", () => {
  it.each([
    ["system", true, "dark"],
    ["system", false, "light"],
    ["dark", false, "dark"],
    ["light", true, "light"],
  ] as const)("%s + systemDark=%s -> %s", (preference, systemPrefersDark, expected) => {
    expect(resolveTheme(preference, systemPrefersDark)).toBe(expected);
  });
});

describe("ui store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("defaults to dark when the system prefers dark", () => {
    const ui = useUiStore();
    ui.init();
    expect(ui.themePreference).toBe("system");
    expect(ui.resolvedTheme).toBe("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("restores a stored preference and ignores invalid values", () => {
    localStorage.setItem("ms.theme", "light");
    const ui = useUiStore();
    ui.init();
    expect(ui.resolvedTheme).toBe("light");

    localStorage.setItem("ms.theme", "neon");
    setActivePinia(createPinia());
    const other = useUiStore();
    other.init();
    expect(other.themePreference).toBe("system");
  });

  it("persists theme, density and sidebar state", () => {
    const ui = useUiStore();
    ui.init();
    ui.setTheme("light");
    ui.setDensity("compact");
    ui.toggleSidebar();

    expect(localStorage.getItem("ms.theme")).toBe("light");
    expect(localStorage.getItem("ms.density")).toBe("compact");
    expect(localStorage.getItem("ms.sidebarCollapsed")).toBe("1");
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(document.documentElement.dataset.density).toBe("compact");
  });

  it("does not throw when localStorage is unavailable", () => {
    const getItem = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const setItem = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const ui = useUiStore();
    expect(() => ui.init()).not.toThrow();
    expect(() => ui.setTheme("dark")).not.toThrow();
    getItem.mockRestore();
    setItem.mockRestore();
  });

  it("follows system changes while the preference is system", () => {
    let listener: ((event: MediaQueryListEvent) => void) | undefined;
    installMatchMedia(true);
    vi.stubGlobal("matchMedia", (query: string) => ({
      matches: true,
      media: query,
      onchange: null,
      addEventListener: (_type: string, callback: (event: MediaQueryListEvent) => void) => {
        listener = callback;
      },
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    const ui = useUiStore();
    ui.init();
    expect(ui.resolvedTheme).toBe("dark");

    listener?.({ matches: false } as MediaQueryListEvent);
    expect(ui.resolvedTheme).toBe("light");
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/ui-store.spec.ts`
Expected: FAIL，`Failed to resolve import "@/stores/ui"`。

- [ ] **Step 3: 实现 `src/stores/ui.ts`**

要求：
- `resolveTheme` 是纯函数。
- storage 读写用 `try/catch` 包裹；key 为 `ms.theme`、`ms.density`、`ms.sidebarCollapsed`。
- `init()` 幂等：只注册一次 `matchMedia("(prefers-color-scheme: dark)")` 监听。
- `resolvedTheme` 用 `computed`；`systemPrefersDark` 变化时自动更新。
- `applyTheme()` 写 `document.documentElement.dataset.theme` 与 `dataset.colorScheme`；`applyDensity()` 写 `dataset.density`。
- 默认 `themePreference = "system"`、`density = "compact"`、`sidebarCollapsed = false`。

- [ ] **Step 4: 在 `main.ts` 安装 Pinia 并初始化 UI**

```ts
import { createPinia } from "pinia";
import { createApp } from "vue";
import App from "./App.vue";
import { useUiStore } from "@/stores/ui";
import "./styles/tokens.css";
import "./styles/base.css";

const pinia = createPinia();
const app = createApp(App);
app.use(pinia);
useUiStore(pinia).init();
app.mount("#app");
```

`App.vue` 保持 `<div class="app-root" />`，Task 9 换成 `RouterView`。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/ui-store.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS，类型检查与 Lint 无错误。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/stores/ui.ts frontend/tests/unit/ui-store.spec.ts frontend/src/main.ts frontend/src/App.vue
git commit -m "feat(frontend): add theme and density ui store

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3：国际化与业务错误文案

**Files:**
- Create: `frontend/src/i18n/zh-CN.json`
- Create: `frontend/src/i18n/index.ts`
- Create: `frontend/src/i18n/errors.ts`
- Create: `frontend/tests/unit/i18n.spec.ts`
- Modify: `frontend/src/main.ts`

**Interfaces:**
- Produces:
  - `const i18n: I18n`（`legacy: false`，`locale: "zh-CN"`）；
  - `translateError(t: (key: string) => string, code: number, fallbackMessage: string): string`。
- Consumes: 无。

- [ ] **Step 1: 写失败测试**

`frontend/tests/unit/i18n.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { translateError } from "@/i18n/errors";
import { i18n } from "@/i18n";

const t = (key: string): string => i18n.global.t(key);

describe("i18n", () => {
  it("loads the Chinese baseline copy", () => {
    expect(t("app.name")).toBe("媒体库整理与刮削");
    expect(t("auth.setupAction")).toBe("创建管理员");
    expect(t("nav.dashboard")).toBe("仪表盘");
  });

  it("defines a message for every backend business error code", () => {
    for (const code of [40001, 40101, 40301, 40401, 40901, 40902, 42201, 42901, 50001, 50002]) {
      expect(t(`errors.${code}`), String(code)).not.toBe(`errors.${code}`);
    }
    expect(t("errors.network")).not.toBe("errors.network");
  });

  it("translates known codes and falls back for unknown ones", () => {
    expect(translateError(t, 40101, "后端消息")).toBe("登录已失效，请重新登录。");
    expect(translateError(t, 99999, "后端消息")).toBe("后端消息");
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/i18n.spec.ts`
Expected: FAIL，`Failed to resolve import "@/i18n"`。

- [ ] **Step 3: 实现 `zh-CN.json`、`index.ts` 与 `errors.ts`**

`zh-CN.json` 至少包含以下 key（可继续补充，但不要改变值）：

```json
{
  "app": {
    "name": "媒体库整理与刮削",
    "skipToContent": "跳到主要内容"
  },
  "common": {
    "retry": "重试",
    "cancel": "取消",
    "loading": "加载中",
    "close": "关闭",
    "notAvailable": "—"
  },
  "nav": {
    "work": "工作",
    "assets": "资产",
    "system": "系统",
    "dashboard": "仪表盘",
    "settings": "设置",
    "devTokens": "设计 token"
  },
  "auth": {
    "loginTitle": "登录",
    "setupTitle": "创建管理员账号",
    "username": "用户名",
    "password": "密码",
    "confirmPassword": "确认密码",
    "loginAction": "登录",
    "setupAction": "创建管理员",
    "alreadyInitialized": "系统已初始化，请登录",
    "usernameRequired": "请输入用户名",
    "passwordRequired": "请输入密码",
    "passwordTooShort": "密码至少需要 8 个字符",
    "passwordMismatch": "两次输入的密码不一致",
    "showPassword": "显示密码",
    "hidePassword": "隐藏密码",
    "rateLimited": "登录尝试过于频繁，请 5 分钟后重试",
    "rateLimitedCountdown": "请在 {seconds} 秒后重试",
    "secretKeyWarning": "请备份 data/secret.key 或 MS_APP_SECRET。密钥丢失后，已保存的 OpenList / TMDB / Bangumi 凭据将无法解密。",
    "offlineTitle": "无法连接服务器",
    "offlineBody": "检查后端是否已启动，或网络是否可达。",
    "logout": "登出"
  },
  "activity": {
    "idle": "空闲",
    "offline": "离线，正在重连"
  },
  "dashboard": {
    "title": "仪表盘",
    "stageNote": "当前构建为阶段 0：应用骨架、登录与初始化已完成。仪表盘将在阶段 2 实现。"
  },
  "dev": {
    "tokensTitle": "设计 token",
    "palette": "色板",
    "typography": "字体与排版",
    "spacing": "间距与圆角",
    "components": "组件状态",
    "primary": "主操作",
    "secondary": "次操作",
    "danger": "危险操作",
    "fieldLabel": "路径",
    "fieldHint": "输入媒体库根路径",
    "fieldError": "路径必须以 / 开头"
  },
  "errors": {
    "40001": "参数校验失败。",
    "40101": "登录已失效，请重新登录。",
    "40301": "没有权限执行该操作。",
    "40401": "资源不存在。",
    "40901": "操作与当前状态冲突。",
    "40902": "库根路径与已有媒体库重叠。",
    "42201": "元数据源返回错误。",
    "42901": "请求过于频繁，请稍后再试。",
    "50001": "服务器内部错误。",
    "50002": "媒体源操作失败。",
    "network": "无法连接服务器，请检查网络后重试。",
    "unknown": "操作失败，请重试。"
  }
}
```

`src/i18n/index.ts`：

```ts
import { createI18n } from "vue-i18n";
import zhCN from "./zh-CN.json";

export const i18n = createI18n({
  legacy: false,
  locale: "zh-CN",
  fallbackLocale: "zh-CN",
  messages: { "zh-CN": zhCN },
});
```

`src/i18n/errors.ts`：

```ts
export function translateError(
  t: (key: string) => string,
  code: number,
  fallbackMessage: string,
): string {
  const key = `errors.${code}`;
  const translated = t(key);
  if (translated !== key) return translated;
  return fallbackMessage || t("errors.unknown");
}
```

- [ ] **Step 4: 在 `main.ts` 安装 i18n**

```ts
import { i18n } from "@/i18n";
// ...
app.use(i18n);
document.title = i18n.global.t("app.name");
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/i18n.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/i18n frontend/tests/unit/i18n.spec.ts frontend/src/main.ts
git commit -m "feat(frontend): add zh-CN i18n and error copy

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4：OpenAPI 类型生成、请求客户端与错误映射

**Files:**
- Create: `frontend/scripts/generate-openapi.mjs`
- Create: `frontend/openapi.json`（生成）
- Create: `frontend/src/api/schema.d.ts`（生成）
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/api/normalize.ts`
- Create: `frontend/src/api/query-client.ts`
- Create: `frontend/src/api/auth.ts`
- Create: `frontend/tests/unit/api-normalize.spec.ts`
- Create: `frontend/tests/unit/api-client.spec.ts`
- Create: `frontend/tests/unit/api-auth.spec.ts`
- Modify: `frontend/src/i18n/errors.ts`
- Modify: `frontend/src/main.ts`

**Interfaces:**
- Produces:
  - `type AppError`（`code: number`、`httpStatus: number`、`detail: unknown`）；
  - `const NETWORK_ERROR_CODE = -1`；
  - `normalizeError(error: unknown): AppError`；
  - `unwrap<T>(result: { data?: unknown; error?: unknown; response: Response }): T`；
  - `request<T>(operation: Promise<{ data?: unknown; error?: unknown; response: Response }>): Promise<T>`；
  - `setCsrfToken(token: string): void`；
  - `setUnauthorizedHandler(handler: (() => void) | null): void`；
  - `shouldRetry(failureCount: number, error: unknown): boolean`；
  - `createQueryClient(): QueryClient`；
  - `getAuthStatus(): Promise<AuthStatus>`；
  - `getMe(): Promise<AuthData>`；
  - `login(username: string, password: string): Promise<AuthData>`；
  - `setup(username: string, password: string): Promise<AuthData>`；
  - `logout(): Promise<void>`。

- [ ] **Step 1: 创建 OpenAPI 生成脚本**

`frontend/scripts/generate-openapi.mjs`：

```js
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const frontendRoot = resolve(here, "..");
const backendRoot = resolve(frontendRoot, "../backend");

const python = `
from app.config import Settings
from app.main import create_app
import json, sys
json.dump(create_app(Settings()).openapi(), sys.stdout, ensure_ascii=False, indent=2)
`;

const output = execFileSync("uv", ["run", "python", "-c", python], {
  cwd: backendRoot,
  encoding: "utf8",
  maxBuffer: 64 * 1024 * 1024,
});

JSON.parse(output);
writeFileSync(resolve(frontendRoot, "openapi.json"), output);
console.log("Wrote openapi.json");
```

Run: `cd frontend && pnpm openapi`
Expected: 生成 `openapi.json` 与 `src/api/schema.d.ts`；`openapi.json` 的 `info.title` 为 `Media Scraper API`。

- [ ] **Step 2: 写失败的 normalize 测试**

`frontend/tests/unit/api-normalize.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { AppError, NETWORK_ERROR_CODE, normalizeError, unwrap } from "@/api/normalize";
import { shouldRetry } from "@/api/query-client";

describe("unwrap", () => {
  it("returns the data field of a success envelope", () => {
    const result = unwrap<{ ok: boolean }>({
      data: { code: 0, data: { ok: true } },
      response: new Response(null, { status: 200 }),
    });
    expect(result).toEqual({ ok: true });
  });

  it("throws an AppError carrying the business code and HTTP status", () => {
    expect(() =>
      unwrap({
        error: { code: 40101, message: "未登录或会话已失效", detail: null },
        response: new Response(null, { status: 401 }),
      }),
    ).toThrowError(
      expect.objectContaining({ code: 40101, httpStatus: 401, message: "未登录或会话已失效" }),
    );
  });

  it("falls back to 50001 when a response has neither data nor error", () => {
    expect(() => unwrap({ response: new Response(null, { status: 500 }) })).toThrowError(
      expect.objectContaining({ code: 50001, httpStatus: 500 }),
    );
  });
});

describe("normalizeError", () => {
  it("passes AppError through", () => {
    const original = new AppError(40301, "无权限", 403);
    expect(normalizeError(original)).toBe(original);
  });

  it("wraps unknown errors as network errors", () => {
    const error = normalizeError(new TypeError("fetch failed"));
    expect(error.code).toBe(NETWORK_ERROR_CODE);
    expect(error.httpStatus).toBe(0);
  });
});

describe("shouldRetry", () => {
  it("stops after two failures", () => {
    expect(shouldRetry(2, new Error("boom"))).toBe(false);
  });

  it("does not retry client errors", () => {
    expect(shouldRetry(0, new AppError(40401, "资源不存在", 404))).toBe(false);
    expect(shouldRetry(0, new AppError(42901, "限速", 429))).toBe(false);
  });

  it("retries network and server errors", () => {
    expect(shouldRetry(0, new AppError(NETWORK_ERROR_CODE, "网络", 0))).toBe(true);
    expect(shouldRetry(0, new AppError(50001, "服务器", 500))).toBe(true);
  });
});
```

- [ ] **Step 3: 写失败的 client 测试**

`frontend/tests/unit/api-client.spec.ts`：

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { api, setCsrfToken, setUnauthorizedHandler } from "@/api/client";
import { request } from "@/api/normalize";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

// openapi-fetch 可能用 Request 或 (url, init) 调用 fetch；两种都归一化。
function requestOf(call: unknown[]): Request {
  const input = call[0];
  if (input instanceof Request) return input;
  return new Request(input as string | URL, call[1] as RequestInit);
}

afterEach(() => {
  setCsrfToken("");
  setUnauthorizedHandler(null);
});

describe("api client", () => {
  it("sends the CSRF token on unsafe methods only", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ code: 0, data: { setup_required: false, auth_disabled: false, version: "0.1.0" } }))
      .mockResolvedValueOnce(jsonResponse({ code: 0, data: { user: { id: 1, username: "admin", created_at_ms: 0 }, csrf_token: "csrf", auth_disabled: false } }));
    vi.stubGlobal("fetch", fetchMock);
    setCsrfToken("csrf-token");

    await request(api.GET("/api/v1/auth/status"));
    expect(requestOf(fetchMock.mock.calls[0]!).headers.get("X-CSRF-Token")).toBeNull();

    await request(
      api.POST("/api/v1/auth/login", {
        body: { username: "admin", password: "password123" },
      }),
    );
    expect(requestOf(fetchMock.mock.calls[1]!).headers.get("X-CSRF-Token")).toBe("csrf-token");
  });

  it("invokes the unauthorized handler on 401 responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ code: 40101, message: "未登录或会话已失效", detail: null }, 401)),
    );
    const handler = vi.fn();
    setUnauthorizedHandler(handler);

    await expect(request(api.GET("/api/v1/auth/me"))).rejects.toMatchObject({ code: 40101 });
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("does not call the handler after it is cleared", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ code: 40101, message: "未登录或会话已失效", detail: null }, 401)),
    );
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    setUnauthorizedHandler(null);

    await expect(request(api.GET("/api/v1/auth/me"))).rejects.toMatchObject({ code: 40101 });
    expect(handler).not.toHaveBeenCalled();
  });
});
```

- [ ] **Step 4: 写失败的 auth 测试**

`frontend/tests/unit/api-auth.spec.ts`：

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { getAuthStatus, getMe, logout, setup } from "@/api/auth";
import { NETWORK_ERROR_CODE } from "@/api/normalize";
import { setCsrfToken } from "@/api/client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => setCsrfToken(""));

describe("auth api", () => {
  it("unwraps status and me responses", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ code: 0, data: { setup_required: true, auth_disabled: false, version: "0.1.0" } }))
      .mockResolvedValueOnce(jsonResponse({ code: 0, data: { user: { id: 1, username: "admin", created_at_ms: 0 }, csrf_token: "csrf", auth_disabled: false } }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getAuthStatus()).resolves.toEqual({
      setup_required: true,
      auth_disabled: false,
      version: "0.1.0",
    });
    await expect(getMe()).resolves.toMatchObject({ user: { id: 1, username: "admin" } });
  });

  it("throws AppError for a setup conflict", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ code: 40901, message: "系统已初始化", detail: null }, 409)),
    );
    await expect(setup("admin", "password123")).rejects.toMatchObject({
      code: 40901,
      httpStatus: 409,
      message: "系统已初始化",
    });
  });

  it("wraps network failures with NETWORK_ERROR_CODE", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    await expect(getMe()).rejects.toMatchObject({ code: NETWORK_ERROR_CODE, httpStatus: 0 });
  });

  it("returns void for logout", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { ok: true } })));
    await expect(logout()).resolves.toBeUndefined();
  });
});
```

- [ ] **Step 5: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/api-normalize.spec.ts tests/unit/api-client.spec.ts tests/unit/api-auth.spec.ts`
Expected: FAIL，缺少 `@/api/normalize`、`@/api/client`、`@/api/auth`。

- [ ] **Step 6: 实现 `src/api/normalize.ts`**

要求：
- `AppError` 继承 `Error`，包含 `code`、`httpStatus`、`detail`，`name = "AppError"`。
- `NETWORK_ERROR_CODE = -1`。
- `unwrap<T>`：有 `error` 时先用 `isErrorEnvelope(error)` 判断是否为 `{code:number,message:string}`；是则抛 `AppError`，不是（例如 fetch 抛出的 `TypeError`）则 `throw normalizeError(error)`。有 `data` 时返回 `(data as { code: number; data: T }).data`；两者都没有时抛 `50001`。
- `normalizeError`：`AppError` 原样返回；其他包装为 `NETWORK_ERROR_CODE`、`httpStatus 0`。
- `request<T>`：`try { return unwrap<T>(await operation) } catch (error) { throw normalizeError(error) }`。
- 所有 `as` 断言只在这个文件里。

- [ ] **Step 7: 实现 `src/api/client.ts`**

要求：
- `createClient<paths>({ credentials: "same-origin", fetch: (input, init) => globalThis.fetch(input, init) })`，不设置 `baseUrl`。显式转发 `fetch` 是为了让测试在导入模块后仍能 `vi.stubGlobal("fetch", ...)`。
- 中间件 `onRequest`：方法不在 `GET/HEAD/OPTIONS` 且 `csrfToken` 非空时设置 `X-CSRF-Token`。
- 中间件 `onResponse`：`response.status === 401` 时调用 `unauthorizedHandler?.()`。
- `setCsrfToken`、`setUnauthorizedHandler` 是模块级函数；不引用 Pinia。
- 导出 `api`。

- [ ] **Step 8: 实现 `src/api/auth.ts`**

函数签名见 Interfaces。实现方式：调用 `api.GET("/api/v1/auth/me")` 等，交给 `request<...>()`；`logout` 使用 `POST /api/v1/auth/logout` 并丢弃返回值。

- [ ] **Step 9: 实现 `src/api/query-client.ts`**

要求：
- `shouldRetry(failureCount, error)`：`failureCount >= 2` 返回 `false`；`error instanceof AppError && error.httpStatus >= 400 && error.httpStatus < 500` 返回 `false`；否则 `true`。
- `createQueryClient()`：`queries.retry = shouldRetry`、`queries.staleTime = 30_000`、`mutations.retry = false`。

- [ ] **Step 10: 修改 `src/i18n/errors.ts` 的网络错误映射**

`NETWORK_ERROR_CODE` 对应 `t("errors.network")`：

```ts
import { NETWORK_ERROR_CODE } from "@/api/normalize";

export function translateError(
  t: (key: string) => string,
  code: number,
  fallbackMessage: string,
): string {
  if (code === NETWORK_ERROR_CODE) return t("errors.network");
  const key = `errors.${code}`;
  const translated = t(key);
  if (translated !== key) return translated;
  return fallbackMessage || t("errors.unknown");
}
```

- [ ] **Step 11: 在 `main.ts` 安装 TanStack Query**

```ts
import { VueQueryPlugin } from "@tanstack/vue-query";
import { createQueryClient } from "@/api/query-client";
// ...
app.use(VueQueryPlugin, { queryClient: createQueryClient() });
```

- [ ] **Step 12: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/api-normalize.spec.ts tests/unit/api-client.spec.ts tests/unit/api-auth.spec.ts tests/unit/i18n.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 13: 提交**

```bash
git add frontend/scripts frontend/openapi.json frontend/src/api frontend/tests/unit/api-*.spec.ts frontend/src/i18n/errors.ts frontend/src/main.ts
git commit -m "feat(frontend): add generated api client and error mapping

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5：会话 Store

**Files:**
- Create: `frontend/src/stores/session.ts`
- Create: `frontend/tests/unit/session-store.spec.ts`
- Modify: `frontend/src/main.ts`（安装 401 处理时使用；Task 7 完成）

**Interfaces:**
- Consumes: `@/api/auth` 的五个函数；`@/api/client` 的 `setCsrfToken`；`@/api/normalize` 的 `AppError`、`normalizeError`。
- Produces:
  - `type SessionMode = "unknown" | "authenticated" | "login" | "setup" | "error"`；
  - `useSessionStore()` 返回：
    - `user: Ref<User | null>`
    - `csrfToken: Ref<string>`
    - `authDisabled: Ref<boolean>`
    - `mode: Ref<SessionMode>`
    - `bootError: Ref<AppError | null>`
    - `version: Ref<string>`
    - `loading: Ref<boolean>`
    - `isAuthenticated: ComputedRef<boolean>`
    - `load(): Promise<void>`
    - `retry(): Promise<void>`
    - `applyAuth(auth: AuthData): void`
    - `clear(): void`
    - `login(username: string, password: string): Promise<void>`
    - `setup(username: string, password: string): Promise<void>`
    - `logout(): Promise<void>`

- [ ] **Step 1: 写失败测试**

`frontend/tests/unit/session-store.spec.ts`：

```ts
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError, NETWORK_ERROR_CODE } from "@/api/normalize";
import { useSessionStore } from "@/stores/session";

vi.mock("@/api/auth", () => ({
  getMe: vi.fn(),
  getAuthStatus: vi.fn(),
  login: vi.fn(),
  setup: vi.fn(),
  logout: vi.fn(),
}));

vi.mock("@/api/client", () => ({
  setCsrfToken: vi.fn(),
}));

const authApi = await import("@/api/auth");
const clientApi = await import("@/api/client");

const authData = {
  user: { id: 1, username: "admin", created_at_ms: 0 },
  csrf_token: "csrf-token",
  auth_disabled: false,
};

describe("session store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it("loads an authenticated session and installs the CSRF token", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue(authData);
    const session = useSessionStore();
    await session.load();

    expect(session.mode).toBe("authenticated");
    expect(session.user?.username).toBe("admin");
    expect(session.isAuthenticated).toBe(true);
    expect(clientApi.setCsrfToken).toHaveBeenCalledWith("csrf-token");
  });

  it("deduplicates concurrent loads", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue(authData);
    const session = useSessionStore();
    await Promise.all([session.load(), session.load()]);
    expect(authApi.getMe).toHaveBeenCalledTimes(1);
  });

  it("routes to setup when /auth/me is 401 and setup is required", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(new AppError(40101, "未登录", 401));
    vi.mocked(authApi.getAuthStatus).mockResolvedValue({
      setup_required: true,
      auth_disabled: false,
      version: "0.1.0",
    });
    const session = useSessionStore();
    await session.load();

    expect(session.mode).toBe("setup");
    expect(session.version).toBe("0.1.0");
  });

  it("routes to login when /auth/me is 401 and setup is complete", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(new AppError(40101, "未登录", 401));
    vi.mocked(authApi.getAuthStatus).mockResolvedValue({
      setup_required: false,
      auth_disabled: false,
      version: "0.1.0",
    });
    const session = useSessionStore();
    await session.load();
    expect(session.mode).toBe("login");
  });

  it("treats a network failure at boot as unavailable, not logged out", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(
      new AppError(NETWORK_ERROR_CODE, "无法连接服务器", 0),
    );
    const session = useSessionStore();
    await session.load();

    expect(session.mode).toBe("error");
    expect(session.bootError?.code).toBe(NETWORK_ERROR_CODE);
    expect(authApi.getAuthStatus).not.toHaveBeenCalled();
  });

  it("enters the app when auth is disabled", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue({
      user: { id: 0, username: "admin", created_at_ms: 0 },
      csrf_token: "",
      auth_disabled: true,
    });
    const session = useSessionStore();
    await session.load();

    expect(session.mode).toBe("authenticated");
    expect(session.authDisabled).toBe(true);
    expect(session.user?.id).toBe(0);
  });

  it("clears the session and CSRF token", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue(authData);
    const session = useSessionStore();
    await session.load();
    session.clear();

    expect(session.user).toBeNull();
    expect(session.mode).toBe("login");
    expect(clientApi.setCsrfToken).toHaveBeenLastCalledWith("");
  });

  it("applies the session returned by login", async () => {
    vi.mocked(authApi.login).mockResolvedValue(authData);
    const session = useSessionStore();
    await session.login("admin", "password123");

    expect(session.mode).toBe("authenticated");
    expect(session.user?.username).toBe("admin");
    expect(clientApi.setCsrfToken).toHaveBeenLastCalledWith("csrf-token");
  });

  it("keeps the mode unchanged when login fails", async () => {
    vi.mocked(authApi.login).mockRejectedValue(new AppError(40101, "用户名或密码错误", 401));
    const session = useSessionStore();
    await expect(session.login("admin", "wrong")).rejects.toMatchObject({ code: 40101 });
    expect(session.mode).toBe("unknown");
  });

  it("logs out through the API and clears local state", async () => {
    vi.mocked(authApi.logout).mockResolvedValue(undefined);
    vi.mocked(authApi.getMe).mockResolvedValue(authData);
    const session = useSessionStore();
    await session.load();
    await session.logout();

    expect(authApi.logout).toHaveBeenCalledTimes(1);
    expect(session.mode).toBe("login");
  });

  it("retries after a boot error", async () => {
    vi.mocked(authApi.getMe)
      .mockRejectedValueOnce(new AppError(NETWORK_ERROR_CODE, "无法连接", 0))
      .mockResolvedValueOnce(authData);
    const session = useSessionStore();
    await session.load();
    expect(session.mode).toBe("error");

    await session.retry();
    expect(session.mode).toBe("authenticated");
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/session-store.spec.ts`
Expected: FAIL，`Failed to resolve import "@/stores/session"`。

- [ ] **Step 3: 实现 `src/stores/session.ts`**

要求：
- Pinia setup store。
- `load()` 只在 `mode === "unknown"` 时执行；用 **store 内局部变量** `loadPromise` 去重（不要放模块级，避免多个 Pinia 实例与测试串扰）。
- `getMe()` 成功 → `applyAuth`。
- `getMe()` 抛 `AppError` 且 `httpStatus === 401` → 调 `getAuthStatus()`：成功则 `setup_required ? "setup" : "login"`；失败则 `mode = "error"`。
- 其他错误 → `mode = "error"`，`bootError = normalizeError(error)`；**不得**设置 `login`。
- `applyAuth` 写 user、csrfToken、authDisabled，调 `setCsrfToken`，`mode = "authenticated"`。
- `clear` 清空 user / csrf / authDisabled，`setCsrfToken("")`，`mode = "login"`。
- `retry` 重置 `mode = "unknown"`、`bootError = null` 后再次 `load()`。
- `login` / `setup` 成功后 `applyAuth`；失败原样抛出，不改 `mode`。
- `logout` 调 API 后 `clear()`；API 失败也 `clear()`？——本计划选择：API 失败时仍 `clear()` 本地状态并抛出错误，由页面提示；服务端 cookie 可能仍在，下一次请求会再次 401 并回到登录页。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/session-store.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/stores/session.ts frontend/tests/unit/session-store.spec.ts
git commit -m "feat(frontend): add session store with boot and csrf handling

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6：路由、守卫与 401 跳转

**Files:**
- Create: `frontend/src/router/return-to.ts`
- Create: `frontend/src/router/index.ts`
- Create: `frontend/src/router/guards.ts`
- Create: `frontend/src/pages/LoginPage.vue`（本任务先做最小占位，Task 8 实现表单）
- Create: `frontend/src/pages/SetupPage.vue`（同上）
- Create: `frontend/src/pages/DashboardPage.vue`（本任务先做最小占位，Task 9 实现外壳内容）
- Create: `frontend/src/pages/UnavailablePage.vue`
- Create: `frontend/tests/unit/return-to.spec.ts`
- Create: `frontend/tests/unit/router-guards.spec.ts`
- Create: `frontend/tests/component/unavailable-page.spec.ts`
- Modify: `frontend/src/main.ts`
- Modify: `frontend/src/App.vue`

**Interfaces:**
- Consumes: `SessionMode`、`useSessionStore`、`setUnauthorizedHandler`。
- Produces:
  - `safeReturnTo(value: unknown, fallback?: string): string`；
  - `interface SessionBoot { readonly mode: SessionMode; readonly isAuthenticated: boolean; load(): Promise<void>; clear(): void }`；
  - `installGuards(router: Router, session: SessionBoot): void`；
  - `createUnauthorizedRedirect(router: Router, session: SessionBoot): () => void`；
  - `installUnauthorizedRedirect(router: Router, session: SessionBoot): void`；
  - `createAppRouter(): Router`。

- [ ] **Step 1: 写失败的 returnTo 测试**

`frontend/tests/unit/return-to.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { safeReturnTo } from "@/router/return-to";

describe("safeReturnTo", () => {
  it("accepts same-origin absolute paths with query strings", () => {
    expect(safeReturnTo("/libraries/2?tab=series")).toBe("/libraries/2?tab=series");
    expect(safeReturnTo("/?tab=x")).toBe("/?tab=x");
  });

  it.each([
    "https://evil.example",
    "//evil.example",
    "/\\evil.example",
    "javascript:alert(1)",
    "",
    "libraries",
    "/login",
    "/setup",
    "/unavailable",
    null,
    ["/libraries"],
  ])("rejects %j", (value) => {
    expect(safeReturnTo(value)).toBe("/");
  });

  it("uses the provided fallback", () => {
    expect(safeReturnTo("https://evil.example", "/dashboard")).toBe("/dashboard");
  });
});
```

- [ ] **Step 2: 写失败的守卫测试**

`frontend/tests/unit/router-guards.spec.ts`：

```ts
import { createMemoryHistory, createRouter } from "vue-router";
import { describe, expect, it, vi } from "vitest";
import { createUnauthorizedRedirect, installGuards, type SessionBoot } from "@/router/guards";
import { createAppRouter, routes } from "@/router";
import type { SessionMode } from "@/stores/session";

function fakeSession(mode: SessionMode, authenticated = mode === "authenticated"): SessionBoot & {
  load: ReturnType<typeof vi.fn>;
  clear: ReturnType<typeof vi.fn>;
} {
  return {
    mode,
    isAuthenticated: authenticated,
    load: vi.fn(async () => {}),
    clear: vi.fn(),
  };
}

function makeRouter() {
  return createRouter({ history: createMemoryHistory(), routes });
}

describe("router guards", () => {
  it("sends unauthenticated users to login with returnTo", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("login"));
    await router.push("/");
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.returnTo).toBe("/");
  });

  it("sends setup-required users to setup", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("setup"));
    await router.push("/");
    expect(router.currentRoute.value.name).toBe("setup");
  });

  it("sends boot errors to the unavailable page", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("error"));
    await router.push("/");
    expect(router.currentRoute.value.name).toBe("unavailable");
  });

  it("allows authenticated users into the dashboard", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("authenticated"));
    await router.push("/");
    expect(router.currentRoute.value.name).toBe("dashboard");
  });

  it("redirects authenticated users away from login and setup", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("authenticated"));
    await router.push("/login");
    expect(router.currentRoute.value.name).toBe("dashboard");

    await router.push("/setup");
    expect(router.currentRoute.value.name).toBe("dashboard");
  });

  it("keeps an authenticated returnTo and rejects an external one", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("authenticated"));
    await router.push({ name: "login", query: { returnTo: "/?tab=x" } });
    expect(router.currentRoute.value.fullPath).toBe("/?tab=x");

    await router.push({ name: "login", query: { returnTo: "https://evil.example" } });
    expect(router.currentRoute.value.fullPath).toBe("/");
  });

  it("creates an app router with the public and private routes", () => {
    const router = createAppRouter();
    expect(router.getRoutes().some((route) => route.name === "login")).toBe(true);
    expect(router.getRoutes().some((route) => route.name === "dashboard")).toBe(true);
  });

  it("sends login to setup when setup is required and setup to login when initialized", async () => {
    const setupRouter = makeRouter();
    installGuards(setupRouter, fakeSession("setup"));
    await setupRouter.push("/login");
    expect(setupRouter.currentRoute.value.name).toBe("setup");

    const loginRouter = makeRouter();
    installGuards(loginRouter, fakeSession("login"));
    await loginRouter.push("/setup");
    expect(loginRouter.currentRoute.value.name).toBe("login");
    expect(loginRouter.currentRoute.value.query.initialized).toBe("1");
  });
});

describe("unauthorized redirect", () => {
  it("clears the session and redirects once for concurrent 401s", async () => {
    const router = makeRouter();
    await router.push("/");
    const session = fakeSession("authenticated");
    const redirect = createUnauthorizedRedirect(router, session);
    const push = vi.spyOn(router, "push");

    redirect();
    redirect();
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(session.clear).toHaveBeenCalledTimes(1);
    expect(push).toHaveBeenCalledTimes(1);
    expect(router.currentRoute.value.name).toBe("login");
  });
});
```

- [ ] **Step 3: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/return-to.spec.ts tests/unit/router-guards.spec.ts`
Expected: FAIL，缺少 `@/router/...`。

- [ ] **Step 4: 实现 `src/router/return-to.ts`**

规则：
- 只接受 `string`；
- 必须以 `/` 开头；
- 不能以 `//` 开头；
- 不含 `\`、不含 `://`、不含控制字符；
- 去掉查询串后的 path 不在 `/login`、`/setup`、`/unavailable` 中；
- 否则返回 `fallback`（默认 `/`）。

- [ ] **Step 5: 实现 `src/router/index.ts`**

```ts
import { createRouter, createWebHistory, type RouteRecordRaw } from "vue-router";

declare module "vue-router" {
  interface RouteMeta {
    public?: boolean;
    titleKey?: string;
  }
}

export const routes: RouteRecordRaw[] = [
  {
    path: "/setup",
    name: "setup",
    component: () => import("@/pages/SetupPage.vue"),
    meta: { public: true, titleKey: "auth.setupTitle" },
  },
  {
    path: "/login",
    name: "login",
    component: () => import("@/pages/LoginPage.vue"),
    meta: { public: true, titleKey: "auth.loginTitle" },
  },
  {
    path: "/unavailable",
    name: "unavailable",
    component: () => import("@/pages/UnavailablePage.vue"),
    meta: { public: true, titleKey: "auth.offlineTitle" },
  },
  {
    path: "/",
    name: "dashboard",
    component: () => import("@/pages/DashboardPage.vue"),
    meta: { titleKey: "nav.dashboard" },
  },
  { path: "/:pathMatch(.*)*", redirect: "/" },
];

export function createAppRouter() {
  return createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    routes,
    scrollBehavior: () => ({ top: 0 }),
  });
}
```

- [ ] **Step 6: 实现 `src/router/guards.ts`**

`installGuards` 逻辑：
1. `await session.load()`。
2. `to.meta.public`：
   - 已认证且目标是 `login` / `setup` → `safeReturnTo(to.query.returnTo, "/")`；
   - `login` 且 `mode === "setup"` → 重定向 `setup`（保留 query）；
   - `setup` 且 `mode === "login"` → 重定向 `login`，query 增加 `initialized: "1"`；
   - 其余放行。
3. 非公开路由按 `mode`：`authenticated` 放行；`setup` / `login` 带 `returnTo: to.fullPath`；其他 → `unavailable` 带 `returnTo`。

`createUnauthorizedRedirect`：
- 如果 `!session.isAuthenticated` 或已在跳转中，直接返回；
- 设置 `redirecting = true`，`session.clear()`，`safeReturnTo(router.currentRoute.value.fullPath)`，`router.push({ name: "login", query: { returnTo } }).finally(() => { redirecting = false })`。

`installUnauthorizedRedirect` 调 `setUnauthorizedHandler(createUnauthorizedRedirect(router, session))`。

- [ ] **Step 7: 创建四个最小页面**

- `LoginPage.vue`：`<main class="auth-page"><h1>{{ t("auth.loginTitle") }}</h1></main>`，使用 `useI18n`。
- `SetupPage.vue`：`<main class="auth-page"><h1>{{ t("auth.setupTitle") }}</h1></main>`。
- `DashboardPage.vue`：`<main class="page"><h1>{{ t("dashboard.title") }}</h1></main>`。
- `UnavailablePage.vue`：显示 `t("auth.offlineTitle")`、`t("auth.offlineBody")`、一个 `data-testid="retry"` 按钮 `t("common.retry")`；按钮调用 `useSessionStore().retry()`。重试后按模式导航：`authenticated` → `safeReturnTo(route.query.returnTo)`，`setup` → `/setup`，`login` → `/login`，仍是 `error` → 留在本页并显示 `t("errors.network")`。

`frontend/tests/component/unavailable-page.spec.ts`：

```ts
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { describe, expect, it, vi } from "vitest";
import { i18n } from "@/i18n";
import UnavailablePage from "@/pages/UnavailablePage.vue";
import { useSessionStore } from "@/stores/session";

describe("UnavailablePage", () => {
  it("retries and returns to the requested path", async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: "/unavailable", name: "unavailable", component: UnavailablePage },
        { path: "/", name: "dashboard", component: { template: "<div />" } },
      ],
    });
    await router.push({ name: "unavailable", query: { returnTo: "/" } });
    await router.isReady();
    const pinia = createPinia();
    setActivePinia(pinia);
    const session = useSessionStore(pinia);
    vi.spyOn(session, "retry").mockImplementation(async () => {
      session.applyAuth({
        user: { id: 1, username: "admin", created_at_ms: 0 },
        csrf_token: "csrf",
        auth_disabled: false,
      });
    });

    const wrapper = mount(UnavailablePage, { global: { plugins: [i18n, router, pinia] } });
    await wrapper.get('[data-testid="retry"]').trigger("click");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("dashboard");
  });
});
```

- [ ] **Step 8: 在 `main.ts` 安装路由与守卫，替换 `App.vue`**

`App.vue`：

```vue
<script setup lang="ts">
import { RouterView } from "vue-router";
</script>

<template>
  <RouterView />
</template>
```

`main.ts`：

```ts
import { createPinia } from "pinia";
import { createApp } from "vue";
import { VueQueryPlugin } from "@tanstack/vue-query";
import App from "./App.vue";
import { createQueryClient } from "@/api/query-client";
import { i18n } from "@/i18n";
import { createAppRouter } from "@/router";
import { installGuards, installUnauthorizedRedirect } from "@/router/guards";
import { useSessionStore } from "@/stores/session";
import { useUiStore } from "@/stores/ui";
import "./styles/tokens.css";
import "./styles/base.css";

const pinia = createPinia();
const router = createAppRouter();
const app = createApp(App);
app.use(pinia);
app.use(router);
app.use(i18n);
app.use(VueQueryPlugin, { queryClient: createQueryClient() });

const session = useSessionStore(pinia);
installGuards(router, session);
installUnauthorizedRedirect(router, session);
useUiStore(pinia).init();

app.mount("#app");
```

- [ ] **Step 9: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/return-to.spec.ts tests/unit/router-guards.spec.ts tests/component/unavailable-page.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 10: 提交**

```bash
git add frontend/src/router frontend/src/pages frontend/tests/unit/return-to.spec.ts frontend/tests/unit/router-guards.spec.ts frontend/src/main.ts frontend/src/App.vue
git commit -m "feat(frontend): add router guards and safe return paths

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7：基础表单组件、登录页与初始化页

**Files:**
- Create: `frontend/src/components/base/AppButton.vue`
- Create: `frontend/src/components/base/AppInput.vue`
- Create: `frontend/src/components/base/Field.vue`
- Create: `frontend/src/components/base/Banner.vue`
- Modify: `frontend/src/pages/LoginPage.vue`（替换 Task 6 的占位实现）
- Modify: `frontend/src/pages/SetupPage.vue`（替换 Task 6 的占位实现）
- Create: `frontend/src/pages/login-rate-limit.ts`
- Create: `frontend/tests/component/login-page.spec.ts`
- Create: `frontend/tests/component/setup-page.spec.ts`
- Create: `frontend/tests/component/field.spec.ts`（同时覆盖 `Field` 与 `AppInput`）

**Interfaces:**
- Consumes: `useSessionStore`、`safeReturnTo`、`translateError`、`i18n`。
- Produces:
  - `AppButton` props：`variant?: "primary" | "secondary" | "danger" | "ghost"`、`type?: "button" | "submit"`、`disabled?: boolean`、`loading?: boolean`；默认插槽。
  - `AppInput` props：`modelValue: string`、`type?: "text" | "password"`、`id?: string`、`autocomplete?: string`、`invalid?: boolean`、`disabled?: boolean`；emit `update:modelValue`。
  - `Field` props：`label: string`、`hint?: string`、`error?: string`、`required?: boolean`；默认插槽暴露 `{ id, describedBy, invalid }`。
  - `Banner` props：`tone?: "info" | "warning" | "danger"`；默认插槽。
  - `frontend/src/pages/login-rate-limit.ts` 导出 `RATE_LIMIT_COOLDOWN_MS = 300_000`（独立模块，因为 `<script setup>` 不能有额外导出）。

- [ ] **Step 1: 写失败的 Field 与 AppInput 组件测试**

`frontend/tests/component/field.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { h } from "vue";
import { describe, expect, it } from "vitest";
import Field from "@/components/base/Field.vue";
import AppInput from "@/components/base/AppInput.vue";
import { i18n } from "@/i18n";

describe("Field", () => {
  it("associates the label, hint and error with the input", () => {
    const wrapper = mount(Field, {
      props: { label: "用户名", hint: "登录名", error: "请输入用户名", required: true },
      slots: {
        default: (slotProps: { id: string; describedBy: string; invalid: boolean }) =>
          h("input", {
            id: slotProps.id,
            "aria-describedby": slotProps.describedBy,
            "aria-invalid": slotProps.invalid,
          }),
      },
    });

    const label = wrapper.get("label");
    const input = wrapper.get("input");
    const describedBy = input.attributes("aria-describedby")!.split(" ");
    expect(label.attributes("for")).toBe(input.attributes("id"));
    expect(describedBy).toHaveLength(2);
    expect(wrapper.text()).toContain("登录名");
    expect(wrapper.text()).toContain("请输入用户名");
    expect(input.attributes("aria-invalid")).toBe("true");
    expect(label.text()).toContain("用户名");
  });
});

describe("AppInput", () => {
  it("toggles password visibility and announces the action", async () => {
    const wrapper = mount(AppInput, {
      props: { modelValue: "secret", type: "password", id: "password" },
      global: { plugins: [i18n] },
    });

    expect(wrapper.get("input").attributes("type")).toBe("password");
    expect(wrapper.get('button[type="button"]').attributes("aria-label")).toBe("显示密码");

    await wrapper.get('button[type="button"]').trigger("click");
    expect(wrapper.get("input").attributes("type")).toBe("text");
    expect(wrapper.get('button[type="button"]').attributes("aria-label")).toBe("隐藏密码");
  });
});
```

- [ ] **Step 2: 写失败的登录页测试**

`frontend/tests/component/login-page.spec.ts`：

```ts
import { mount, flushPromises } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { i18n } from "@/i18n";
import LoginPage from "@/pages/LoginPage.vue";
import { RATE_LIMIT_COOLDOWN_MS } from "@/pages/login-rate-limit";

vi.mock("@/api/auth", () => ({
  getMe: vi.fn(),
  getAuthStatus: vi.fn(),
  login: vi.fn(),
  setup: vi.fn(),
  logout: vi.fn(),
}));

const authApi = await import("@/api/auth");

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/login", name: "login", component: LoginPage },
      { path: "/", name: "dashboard", component: { template: "<div />" } },
      { path: "/setup", name: "setup", component: { template: "<div />" } },
    ],
  });
}

async function mountLogin() {
  const router = makeRouter();
  await router.push("/login");
  await router.isReady();
  const wrapper = mount(LoginPage, {
    global: { plugins: [i18n, router, createPinia()] },
  });
  return { wrapper, router };
}

describe("LoginPage", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it("validates required fields before calling the API", async () => {
    const { wrapper } = await mountLogin();
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(wrapper.text()).toContain("请输入用户名");
    expect(wrapper.text()).toContain("请输入密码");
    expect(authApi.login).not.toHaveBeenCalled();
  });

  it("shows the backend message for invalid credentials", async () => {
    vi.mocked(authApi.login).mockRejectedValue(new AppError(40101, "用户名或密码错误", 401));
    const { wrapper } = await mountLogin();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("wrong-password");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(wrapper.get('[role="alert"]').text()).toContain("用户名或密码错误");
  });

  it("navigates to a safe returnTo after login", async () => {
    vi.mocked(authApi.login).mockResolvedValue({
      user: { id: 1, username: "admin", created_at_ms: 0 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
    const router = makeRouter();
    await router.push({ name: "login", query: { returnTo: "/?tab=x" } });
    await router.isReady();
    const wrapper = mount(LoginPage, { global: { plugins: [i18n, router, createPinia()] } });

    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("password123");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(router.currentRoute.value.fullPath).toBe("/?tab=x");
  });

  it("disables submit during a 429 cooldown and re-enables it afterwards", async () => {
    vi.useFakeTimers();
    vi.mocked(authApi.login).mockRejectedValue(new AppError(42901, "请求过于频繁", 429));
    const { wrapper } = await mountLogin();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("password123");
    await wrapper.get("form").trigger("submit");
    await vi.advanceTimersByTimeAsync(0);

    expect(wrapper.text()).toContain("登录尝试过于频繁");
    expect(wrapper.get('button[type="submit"]').attributes("disabled")).toBeDefined();

    await vi.advanceTimersByTimeAsync(RATE_LIMIT_COOLDOWN_MS + 1000);
    expect(wrapper.get('button[type="submit"]').attributes("disabled")).toBeUndefined();
  });
});
```

- [ ] **Step 3: 写失败的初始化页测试**

`frontend/tests/component/setup-page.spec.ts`：

```ts
import { mount, flushPromises } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { i18n } from "@/i18n";
import SetupPage from "@/pages/SetupPage.vue";

vi.mock("@/api/auth", () => ({
  getMe: vi.fn(),
  getAuthStatus: vi.fn(),
  login: vi.fn(),
  setup: vi.fn(),
  logout: vi.fn(),
}));

const authApi = await import("@/api/auth");

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/setup", name: "setup", component: SetupPage },
      { path: "/login", name: "login", component: { template: "<div />" } },
      { path: "/", name: "dashboard", component: { template: "<div />" } },
    ],
  });
}

async function mountSetup() {
  const router = makeRouter();
  await router.push("/setup");
  await router.isReady();
  const wrapper = mount(SetupPage, { global: { plugins: [i18n, router, createPinia()] } });
  return { wrapper, router };
}

describe("SetupPage", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it("always shows the secret key warning", async () => {
    const { wrapper } = await mountSetup();
    expect(wrapper.text()).toContain("请备份 data/secret.key 或 MS_APP_SECRET");
  });

  it("rejects a short password and a mismatch without calling the API", async () => {
    const { wrapper } = await mountSetup();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("short");
    await wrapper.get("#confirmPassword").setValue("different");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(wrapper.text()).toContain("密码至少需要 8 个字符");
    expect(wrapper.text()).toContain("两次输入的密码不一致");
    expect(authApi.setup).not.toHaveBeenCalled();
  });

  it("creates the admin and enters the app", async () => {
    vi.mocked(authApi.setup).mockResolvedValue({
      user: { id: 1, username: "admin", created_at_ms: 0 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
    const { wrapper, router } = await mountSetup();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("password123");
    await wrapper.get("#confirmPassword").setValue("password123");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("dashboard");
  });

  it("redirects to login when the system is already initialized", async () => {
    vi.mocked(authApi.setup).mockRejectedValue(new AppError(40901, "系统已初始化", 409));
    const { wrapper, router } = await mountSetup();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("password123");
    await wrapper.get("#confirmPassword").setValue("password123");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.initialized).toBe("1");
  });
});
```

- [ ] **Step 4: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/field.spec.ts tests/component/login-page.spec.ts tests/component/setup-page.spec.ts`
Expected: FAIL，组件不存在。

- [ ] **Step 5: 实现四个基础组件**

要求：
- `AppButton`：原生 `<button>`，`type` 默认 `button`；`variant` 默认 `secondary`；`loading` 时 `disabled` 且显示内联 spinner；不使用渐变 / 阴影；主按钮用 `--accent` + `--accent-ink`。
- `AppInput`：原生 `<input>`；路径类输入由调用方传 `class="mono"`；`password` 类型带显示 / 隐藏按钮，按钮 `aria-label` 用 `t("auth.showPassword")` / `t("auth.hidePassword")`。
- `Field`：用 Vue 3.5 `useId()` 生成 id；`aria-describedby` 依次包含 hint 与 error 的 id；错误在有 `error` 时渲染 `role="alert"`；标签 13px/500。
- `Banner`：`role="status"`（warning / danger 用 `role="alert"`），常驻，不自动消失。

- [ ] **Step 6: 实现 `LoginPage.vue`**

要求：
- 窄列布局（最大 420px，垂直居中偏上）。
- 字段：用户名、密码，输入框 id 分别为 `username`、`password`；`autocomplete="username"` / `"current-password"`；首个字段 `autofocus`。
- 客户端校验：用户名非空、密码非空；错误用 `Field` 的 `error` 呈现。
- 提交调 `session.login`；成功 `router.replace(safeReturnTo(route.query.returnTo))`。
- `AppError` 处理：`42901` / `httpStatus 429` → 设置 300 秒冷却，按钮禁用，显示 `t("auth.rateLimited")` 与倒计时；`40101` → 显示 `error.message`；其他 → `translateError`。
- `route.query.initialized === "1"` 时显示 `t("auth.alreadyInitialized")` 的 `Banner`。
- 表单错误放在 `role="alert"` 的元素里；提交中按钮 `loading`。
- 从 `src/pages/login-rate-limit.ts` 导入 `RATE_LIMIT_COOLDOWN_MS`（`300_000`）。

- [ ] **Step 7: 实现 `SetupPage.vue`**

要求：
- 字段：用户名、密码、确认密码，输入框 id 分别为 `username`、`password`、`confirmPassword`；`autocomplete="new-password"`。
- 校验：用户名非空、密码 ≥ 8、两次一致；多条错误同时显示。
- 常驻 `Banner` 显示 `t("auth.secretKeyWarning")`，位于表单下方。
- 提交调 `session.setup`；成功 `router.replace(safeReturnTo(route.query.returnTo))`。
- `40901` → `router.replace({ name: "login", query: { initialized: "1" } })`。
- 其他错误 → `translateError`。

- [ ] **Step 8: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 9: 提交**

```bash
git add frontend/src/components/base frontend/src/pages/LoginPage.vue frontend/src/pages/SetupPage.vue frontend/tests/component
git commit -m "feat(frontend): implement login and setup flows

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 8：AppShell、导航与全局活动条

**Files:**
- Create: `frontend/src/navigation.ts`
- Create: `frontend/src/components/shell/AppShell.vue`
- Create: `frontend/src/components/shell/SidebarNav.vue`
- Create: `frontend/src/components/shell/TopStrip.vue`
- Create: `frontend/src/components/shell/ActivityPill.vue`
- Create: `frontend/src/components/shell/UserMenu.vue`
- Create: `frontend/tests/component/app-shell.spec.ts`
- Create: `frontend/tests/component/dashboard-page.spec.ts`
- Modify: `frontend/src/router/index.ts`（把 `/` 改为布局路由）
- Modify: `frontend/src/pages/DashboardPage.vue`（使用外壳内容）

**Interfaces:**
- Consumes: `useUiStore`、`useSessionStore`、`useI18n`、`useRouter`、`lucide-vue-next`。
- Produces:
  - `interface NavItem { name: string; labelKey: string; icon: Component }`；
  - `interface NavSection { key: string; items: NavItem[] }`；
  - `navSections: NavSection[]`；
  - `AppShell.vue` 作为 `/` 的布局组件，内部渲染 `<RouterView />`。

- [ ] **Step 1: 写失败的 AppShell 测试**

`frontend/tests/component/app-shell.spec.ts`：

```ts
import { mount, flushPromises } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { i18n } from "@/i18n";
import AppShell from "@/components/shell/AppShell.vue";
import { useSessionStore } from "@/stores/session";
import { useUiStore } from "@/stores/ui";

vi.mock("@/api/auth", () => ({
  getMe: vi.fn(),
  getAuthStatus: vi.fn(),
  login: vi.fn(),
  setup: vi.fn(),
  logout: vi.fn(),
}));

const authApi = await import("@/api/auth");

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      {
        path: "/",
        component: AppShell,
        children: [
          { path: "", name: "dashboard", component: { template: "<h1>仪表盘内容</h1>" } },
        ],
      },
      { path: "/login", name: "login", component: { template: "<div />" } },
    ],
  });
}

async function mountShell() {
  const router = makeRouter();
  await router.push("/");
  await router.isReady();
  const pinia = createPinia();
  setActivePinia(pinia);
  await useSessionStore(pinia).load();
  const wrapper = mount(AppShell, { global: { plugins: [i18n, router, pinia] } });
  return { wrapper, router };
}

describe("AppShell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(authApi.getMe).mockResolvedValue({
      user: { id: 1, username: "admin", created_at_ms: 0 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
  });

  it("renders the skip link, navigation and main landmark", async () => {
    const { wrapper } = await mountShell();
    expect(wrapper.get(".skip-link").attributes("href")).toBe("#main");
    expect(wrapper.get('nav[aria-label]')).toBeTruthy();
    expect(wrapper.get("main#main")).toBeTruthy();
    expect(wrapper.get('a[aria-current="page"]').text()).toContain("仪表盘");
    expect(wrapper.get('[data-testid="activity-pill"]').text()).toContain("空闲");
    expect(wrapper.text()).toContain("admin");
  });

  it("logs out and returns to login", async () => {
    vi.mocked(authApi.logout).mockResolvedValue(undefined);
    const { wrapper, router } = await mountShell();
    await wrapper.get('[data-testid="logout"]').trigger("click");
    await flushPromises();

    expect(authApi.logout).toHaveBeenCalledTimes(1);
    expect(router.currentRoute.value.name).toBe("login");
  });

  it("collapses the sidebar through the navigation control", async () => {
    const { wrapper } = await mountShell();
    const ui = useUiStore();
    expect(ui.sidebarCollapsed).toBe(false);

    await wrapper.get('[data-testid="sidebar-toggle"]').trigger("click");
    expect(ui.sidebarCollapsed).toBe(true);
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/app-shell.spec.ts`
Expected: FAIL，组件不存在。

- [ ] **Step 3: 实现 `src/navigation.ts`**

```ts
import { LayoutDashboard } from "lucide-vue-next";
import type { Component } from "vue";

export interface NavItem {
  name: string;
  labelKey: string;
  icon: Component;
}

export interface NavSection {
  key: string;
  items: NavItem[];
}

// 阶段 0 只列已实现页面；审核 / 计划 / 任务 / 媒体库 / 源端点 / 设置随阶段 1–5 加入。
export const navSections: NavSection[] = [
  {
    key: "nav.work",
    items: [{ name: "dashboard", labelKey: "nav.dashboard", icon: LayoutDashboard }],
  },
];
```

- [ ] **Step 4: 实现五个外壳组件**

要求：
- `AppShell`：`<a class="skip-link" href="#main">`；`grid` 布局（`--sidebar-w` + 主区）；`SidebarNav`、`TopStrip`、`<main id="main" tabindex="-1"><RouterView /></main>`；`ui.sidebarCollapsed` 控制折叠；`< 640px` 时侧栏变底部工作栏（CSS 实现，不做 JS 分支）。
- `SidebarNav`：`<nav aria-label="主导航">`；按 `navSections` 分组；每个链接带 Lucide 图标、文本、`aria-current="page"`；折叠时只显示图标并用 `title` / `aria-label` 保留名称；底部有折叠按钮。
- `TopStrip`：面包屑（当前路由 `meta.titleKey` 翻译）；`ActivityPill`；`UserMenu`。
- `ActivityPill`：`data-testid="activity-pill"`；显示 `t("activity.idle")`；按钮可聚焦，阶段 0 点击暂无动作（不伪造任务抽屉）。
- `UserMenu`：用原生 `<details>` / `<summary>` 展示当前用户名；菜单含“设置”（阶段 0 不跳转，标注 `disabled`）与 `data-testid="logout"` 的登出按钮。登出用 `try { await session.logout() } catch (error) { 记录 translateError 文案 } finally { await router.push({ name: "login" }) }`——本地会话必须被清掉，不能停在半登录状态。

- [ ] **Step 5: 把 `/` 改为布局路由**

`src/router/index.ts` 中：

```ts
{
  path: "/",
  component: () => import("@/components/shell/AppShell.vue"),
  children: [
    {
      path: "",
      name: "dashboard",
      component: () => import("@/pages/DashboardPage.vue"),
      meta: { titleKey: "nav.dashboard" },
    },
  ],
},
```

注意：守卫读取 `to.meta.public`；父路由不放 `public`，子路由也不放，因此仍然受保护。

- [ ] **Step 6: 更新 `DashboardPage.vue` 并加测试**

显示 `t("dashboard.title")` 与 `Banner`（`t("dashboard.stageNote")`），不再重复 `<main>` 元素（外壳已提供）。

`frontend/tests/component/dashboard-page.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";
import DashboardPage from "@/pages/DashboardPage.vue";

describe("DashboardPage", () => {
  it("renders the stage 0 notice", () => {
    const wrapper = mount(DashboardPage, { global: { plugins: [i18n] } });
    expect(wrapper.text()).toContain("仪表盘");
    expect(wrapper.text()).toContain("阶段 0");
  });
});
```

- [ ] **Step 7: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/app-shell.spec.ts tests/component/dashboard-page.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 8: 提交**

```bash
git add frontend/src/navigation.ts frontend/src/components/shell frontend/src/router/index.ts frontend/src/pages/DashboardPage.vue frontend/tests/component/app-shell.spec.ts
git commit -m "feat(frontend): add app shell and navigation

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 9：设计 token 展示页、打包预算与最终验证

**Files:**
- Create: `frontend/src/pages/DevTokensPage.vue`
- Create: `frontend/tests/component/dev-tokens-page.spec.ts`
- Create: `frontend/scripts/check-bundle-budget.mjs`
- Create: `frontend/README.md`
- Modify: `frontend/src/router/index.ts`（DEV 下注册 `/dev/tokens`）
- Modify: `frontend/src/pages/UnavailablePage.vue`（最终文案与重试）
- Modify: `.gitignore`（如尚未包含 `frontend/coverage/`）

**Interfaces:**
- Consumes: 全部 token、`AppButton`、`AppInput`、`Field`、`Banner`、`i18n`。
- Produces: `/dev/tokens` 路由（仅 `import.meta.env.DEV`）；`pnpm check:bundle`。

- [ ] **Step 1: 写失败的 DevTokens 测试**

`frontend/tests/component/dev-tokens-page.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";
import DevTokensPage from "@/pages/DevTokensPage.vue";

describe("DevTokensPage", () => {
  it("renders the palette, type scale, spacing and component states", () => {
    const wrapper = mount(DevTokensPage, { global: { plugins: [i18n] } });
    expect(wrapper.text()).toContain("设计 token");
    expect(wrapper.text()).toContain("色板");
    expect(wrapper.text()).toContain("字体与排版");
    expect(wrapper.text()).toContain("间距与圆角");
    expect(wrapper.text()).toContain("组件状态");
    expect(wrapper.get('[data-testid="tokens-primary"]')).toBeTruthy();
    expect(wrapper.get('[data-testid="tokens-danger"]')).toBeTruthy();
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/dev-tokens-page.spec.ts`
Expected: FAIL，页面不存在。

- [ ] **Step 3: 实现 `DevTokensPage.vue`**

要求：
- 展示深色 / 浅色色板（使用 `--bg`、`--surface-1/2/3`、`--line`、`--text`、`--text-muted`、`--accent`、`--info`、`--success`、`--warning`、`--danger`）。
- 展示字体与排版尺度（`--text-2xs` 到 `--text-3xl`），每条带 token 名与数值。
- 展示间距（`--space-1` 到 `--space-8`）与圆角（`--radius-0/1/2`）。
- 展示 `AppButton` 的 primary / secondary / danger / loading / disabled，`Field` 的默认 / hint / error，`Banner` 的 info / warning / danger。
- 页面顶部说明这是开发页面，生产构建不可达。
- `data-testid="tokens-primary"` 与 `data-testid="tokens-danger"` 放在对应按钮上。

- [ ] **Step 4: 注册 `/dev/tokens`（仅开发环境）**

在 `routes` 中：

```ts
...(import.meta.env.DEV
  ? [
      {
        path: "/dev/tokens",
        name: "devTokens",
        component: () => import("@/pages/DevTokensPage.vue"),
        meta: { public: true, titleKey: "nav.devTokens" },
      },
    ]
  : []),
```

- [ ] **Step 5: 实现打包预算脚本**

`frontend/scripts/check-bundle-budget.mjs`：

```js
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { gzipSync } from "node:zlib";

const dist = resolve(process.cwd(), "dist");
const manifest = JSON.parse(readFileSync(resolve(dist, ".vite/manifest.json"), "utf8"));

const entry = Object.values(manifest).find((chunk) => chunk.isEntry && chunk.src.endsWith("src/main.ts"));
if (!entry) {
  console.error("No entry chunk found in dist/.vite/manifest.json");
  process.exit(1);
}

const initial = new Set();
function collect(chunk) {
  if (!chunk || initial.has(chunk.file)) return;
  initial.add(chunk.file);
  for (const imported of chunk.imports ?? []) collect(manifest[imported]);
}
collect(entry);

const bytes = [...initial].reduce(
  (total, file) => total + gzipSync(readFileSync(resolve(dist, file))).length,
  0,
);
const budget = 250 * 1024;
console.log(`Initial JS gzip: ${(bytes / 1024).toFixed(1)} KB / ${(budget / 1024).toFixed(0)} KB`);
if (bytes > budget) {
  console.error("Bundle budget exceeded");
  process.exit(1);
}
```

- [ ] **Step 6: 完善 `UnavailablePage.vue`**

要求：
- 显示 `t("auth.offlineTitle")`、`t("auth.offlineBody")`。
- “重试”按钮调 `session.retry()`；若 `mode === "authenticated"`，`router.replace(safeReturnTo(route.query.returnTo))`；若仍是 `error`，保持当前页并显示 `t("errors.network")`。
- 提供 `data-testid="retry"`。

- [ ] **Step 7: 写 `frontend/README.md`**

内容至少包含：
- 依赖：Node ≥ 22.12、pnpm 12、后端 `uv`。
- 开发：先在 `backend` 运行 `uv run uvicorn app.main:create_app --factory --reload --port 8080`，再在 `frontend` 运行 `pnpm dev`。
- 类型：`pnpm openapi` 从后端生成；`pnpm check:openapi` 检查漂移。
- 测试：`pnpm test`、`pnpm test:coverage`、`pnpm typecheck`、`pnpm lint`、`pnpm build`、`pnpm check:bundle`。
- 生产：`pnpm build` 后，从 `backend` 用 `MS_STATIC_DIR=$PWD/../frontend/dist uv run uvicorn app.main:create_app --factory --port 8080` 验证同源托管。
- 阶段 0 范围与后续阶段。

- [ ] **Step 8: 运行完整质量门禁**

Run:
```bash
cd frontend
pnpm typecheck
pnpm lint
pnpm format:check
pnpm test:coverage
pnpm build
pnpm check:bundle
pnpm check:openapi
```
Expected: 全部以 0 退出；覆盖率不低于阈值；入口 JS gzip < 250KB；`check:openapi` 无 diff。

- [ ] **Step 9: 真实后端冒烟验证**

1. 在 `backend` 启动：`MS_DATA_DIR=/tmp/media-scraper-stage0 uv run uvicorn app.main:create_app --factory --port 8080`
2. 在 `frontend` 启动：`pnpm dev --port 5173`
3. 浏览器打开 `http://127.0.0.1:5173/`：应跳转 `/setup`。
4. 创建管理员（密码 ≥ 8 位），进入仪表盘，看到“空闲”、用户名与阶段 0 说明。
5. 登出：回到 `/login`；用刚创建的账号登录，回到仪表盘。
6. 打开 `http://127.0.0.1:5173/dev/tokens`：色板、排版、按钮与表单状态可见。
7. 停止后端，刷新页面：应显示“无法连接服务器”，点击“重试”在后端恢复后进入应用。
8. 把浏览器宽度调到 375px：侧栏应变为底部工作栏，登录表单与仪表盘可正常操作，无横向滚动；登录页与仪表盘在 1280px 与 375px 下都无布局溢出。

Expected: 八步全部符合；控制台无未处理异常。

- [ ] **Step 10: 提交**

```bash
git add frontend/src/pages/DevTokensPage.vue frontend/tests/component/dev-tokens-page.spec.ts frontend/scripts/check-bundle-budget.mjs frontend/README.md frontend/src/router/index.ts frontend/src/pages/UnavailablePage.vue .gitignore
git commit -m "feat(frontend): add token gallery and quality gates

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## 完成定义

阶段 0 完成时，以下全部成立：

- [ ] `pnpm typecheck`、`pnpm lint`、`pnpm format:check`、`pnpm test:coverage`、`pnpm build`、`pnpm check:bundle`、`pnpm check:openapi` 全部通过。
- [ ] 未登录访问 `/` 跳转 `/login`，登录后回到原路由；`returnTo` 不接受站外地址。
- [ ] 首次启动跳转 `/setup`；已初始化访问 `/setup` 跳转 `/login?initialized=1`。
- [ ] 刷新后会话保持；中途 401 清理会话并只跳转一次。
- [ ] `auth_disabled` 部署不出现登录页。
- [ ] 后端不可达时显示可重试的不可用页，而不是登录页。
- [ ] `/dev/tokens` 在开发环境可见，生产构建不注册该路由。
- [ ] 深色 / 浅色 token 的正文与次文本对比度 ≥ 4.5:1；无大圆角、无柔和投影。
- [ ] 所有用户可见文案来自 `zh-CN.json`。

## 后续计划（本计划不实现）

- 阶段 1：媒体源端点与媒体库列表 / 向导 / 详情概览；引入 Zod、Reka UI、Playwright 首个 E2E。
- 阶段 2：扫描入口、任务中心、SSE 与轮询回退、全局活动条实时状态、真实仪表盘。
- 阶段 3：审核工作台三栏、候选搜索、锁定 / 清除 / 刮削、键盘操作。
- 阶段 4：计划列表 / 账本 / 确认 / 执行 / 撤销。
- 阶段 5：设置页、缓存清理、健康状态、完整 a11y 与视觉基线。
