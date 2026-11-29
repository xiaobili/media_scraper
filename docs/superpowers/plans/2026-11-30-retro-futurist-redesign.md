# Retro-Futurism 控制台前端重构实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把现有 Vue 3 + Vite 前端的 74 个手写 scoped CSS 样式块迁移到 Tailwind CSS 4 + daisyUI 5，并换成参考图定义的 Retro-Futurism 控制台视觉，同时保持行为、测试、可访问性与体积预算不变。

**Architecture:** 新建 `src/styles/app.css` 作为 Tailwind 4 CSS-first 入口，用 daisyUI 5 自定义主题 `ms-dark` / `ms-light` 承载设计 token；现有 `src/components/base/*` 保留 props/emits/`data-testid`，只替换内部实现；Reka UI 继续负责所有浮层的焦点与键盘行为；按 S0–S6 逐域迁移，每片结束应用可发布。

**Tech Stack:** Vue 3.5、TypeScript 5.9、Vite 8、Tailwind CSS 4、daisyUI 5、Reka UI、Pinia、Vue Query、vue-i18n、Vitest、Playwright、axe-core。

**Spec:** `docs/superpowers/specs/2026-11-30-retro-futurist-redesign-design.md`

> **执行结果（2026-11-30）**：S0–S6 的 23 个任务均已执行并通过各自门禁，但页面级迁移为**部分完成**：外壳、主题、基础组件、仪表盘、媒体库/媒体源与设置框架已交付；审核页、计划页及 36 个仍带 scoped CSS 的组件待迁移。详见 spec §16。

## Global Constraints

- 所有命令默认在 `frontend/` 目录执行；Node ≥ 22.12，pnpm 12.15.0。
- Tailwind CSS 4 必须用 CSS-first 配置；**禁止**创建 `tailwind.config.js`。
- daisyUI 5 通过 `@plugin "daisyui"` 引入；主题名必须是 `ms-dark` / `ms-light`。
- 保留 Reka UI：`Drawer`、`ConfirmDialog`、`CommandPalette`、`ShortcutsDialog` 的焦点/键盘行为不得重写。
- 保留现有组件公开 API（props、emits、slots）与 258 个 `data-testid`；允许为骨架变化做等价测试调整。
- 保留这些测试/截图依赖的 hook class：`.data-table--cards`、`.review__grid`、`.review-state-filter`、`.relative-time`、`.toast-host`；可在其上追加工具类，不得删除。
- 行为不变；唯一获批的行为变化是外壳导航由侧栏改为顶栏。
- 正文/状态色对 `--bg/--surface-1/--surface-2/--surface-3` 必须 ≥ 4.5:1；axe serious/critical 必须为 0。
- 首屏 JS gzip ≤ 250KB；审核页与计划详情路由 chunk 各 ≤ 80KB。
- 圆角统一 2px；不使用柔和投影；不使用 `dark:` 变体，颜色一律走 daisyUI 语义色；不伪造后端数据、接口或按钮。
- 媒体库列表只允许卡片网格改表格的表现变化；不加筛选、搜索、视图切换或新 URL 状态。
- 深色是设计与截图评审主目标；首次运行仍按 `system` 偏好解析。
- 每个任务结束提交，提交信息用 Conventional Commits，并附 `Co-Authored-By: Claude Code <noreply@anthropic.com>`。

## Review Focus

1. **首屏主题闪烁**：系统偏好浅色时，JS 运行前页面不应以错误主题或不可读配色出现。Task 1 的 `ui-store` 测试固定 `system` + light → `ms-light`；Task 23 人工核对首屏。
2. **动态类名被 Tailwind 漏扫**：`badge-${tone}` 这类拼接会让样式在生产构建中消失。Task 3 用构建产物 grep 固定 `badge-success` 等类存在。
3. **daisyUI 默认皮肤渗入**：`stats`、`modal`、`table` 自带圆角/阴影。Task 4 用测试固定面板为 2px 圆角、无阴影，最终以截图评审兜底。
4. **浮层焦点与 Esc 回归**：换掉内部样式后，Reka UI 的焦点陷阱、Esc 关闭必须仍工作。Task 5 的 Drawer/ConfirmDialog 测试覆盖。
5. **长路径在 390px 溢出**：路径、ID、矩阵表不得造成页面横向滚动。Task 23 的 Playwright 测试在 390px 断言 `scrollWidth <= clientWidth`。

## File Map

**新建**

- `src/styles/app.css` — Tailwind 入口、daisyUI 主题、基础层
- `src/components/base/AppPanel.vue` — 细边框面板 + 大写标题栏
- `src/components/base/StatStrip.vue` — KPI 数字条
- `src/components/base/AlertBanner.vue` — 顶栏告警
- `src/components/shell/TopNav.vue` — 顶部通栏
- `src/components/shell/Breadcrumbs.vue` — 面包屑
- `src/components/shell/ScanAction.vue` — 顶栏扫描动作
- `src/composables/useNavBadges.ts` — 从 SidebarNav 抽出的计数徽标查询
- `tests/component/app-button.spec.ts`、`banner.spec.ts`、`app-panel.spec.ts`、`stat-strip.spec.ts`、`alert-banner.spec.ts`、`top-nav.spec.ts`、`scan-action.spec.ts`
- `docs/adr/0012-tailwind-daisyui-console.md`

**删除**

- `src/components/shell/SidebarNav.vue`
- `src/components/shell/TopStrip.vue`
- `src/styles/tokens.css`（Task 23 收尾时）

**主要修改**

- `vite.config.ts`、`src/main.ts`、`src/styles/base.css`、`src/stores/ui.ts`
- `src/navigation.ts`、`src/components/shell/AppShell.vue`、`MobileTabBar.vue`、`UserMenu.vue`
- 各页面与 `src/i18n/zh-CN.json`、相关测试、`tests/e2e/assets.spec.ts`

---

### Task 1: 接入 Tailwind 4 + daisyUI 5，建立控制台主题与 token 桥

**Files:**
- Create: `src/styles/app.css`
- Modify: `vite.config.ts`, `src/main.ts`, `src/styles/tokens.css`, `src/stores/ui.ts`, `index.html`
- Create: `docs/adr/0012-tailwind-daisyui-console.md`
- Modify: `docs/frontend-design.md`（顶部状态说明）
- Test: `tests/unit/tokens.spec.ts`, `tests/unit/ui-store.spec.ts`

**Interfaces:**
- Produces: `<html data-theme="ms-dark|ms-light">`；`ui.resolvedTheme` 仍返回 `"dark" | "light"`。
- Produces: daisyUI 主题变量 `--color-base-100/200/300`、`--color-base-content`、`--color-primary`、`--color-primary-content`、`--color-info/success/warning/error`；项目扩展变量用 `--ms-*` 命名：`--ms-surface-3`、`--ms-line`、`--ms-line-strong`、`--ms-muted`、`--ms-faint`、`--ms-accent-hover`、`--ms-danger-hover`、`--ms-focus`、`--ms-grid`、`--ms-overlay`、`--ms-selection`、`--ms-sprocket`。
- Produces: `@theme inline` 把 `--ms-*` 暴露成 Tailwind 颜色工具类：`bg-surface-3`、`border-line`、`border-line-strong`、`text-muted`、`text-faint`、`text-focus`。

- [ ] **Step 1: 改写失败测试**

把 `tests/unit/tokens.spec.ts` 的目标从 `tokens.css` 改为 `app.css`，解析 `@plugin "daisyui/theme"` 块：

```ts
const css = readFileSync(resolve(process.cwd(), "src/styles/app.css"), "utf8");

function themeBlock(name: string): Tokens {
  const blocks = [...css.matchAll(/@plugin\s+"daisyui\/theme"\s*\{([^}]*)\}/g)];
  const body = blocks.map((m) => m[1] ?? "").find((b) => b.includes(`name: "${name}"`));
  if (!body) throw new Error(`missing theme: ${name}`);
  return parseDeclarations(body);
}

describe.each([["ms-dark"], ["ms-light"]])("%s", (name) => {
  const t = themeBlock(name);
  it("keeps text and secondary text at WCAG AA on every surface", () => {
    for (const surface of ["--color-base-100", "--color-base-200", "--color-base-300", "--ms-surface-3"]) {
      for (const fg of ["--color-base-content", "--ms-muted", "--ms-faint"]) {
        expect(contrast(t[fg]!, t[surface]!), `${fg} on ${surface}`).toBeGreaterThanOrEqual(4.5);
      }
    }
  });
  it("keeps status colors at WCAG AA", () => {
    for (const token of ["--color-info", "--color-success", "--color-warning", "--color-error"]) {
      expect(contrast(t[token]!, t["--color-base-100"]!), `${token} on base-100`).toBeGreaterThanOrEqual(4.5);
    }
    expect(contrast(t["--color-primary-content"]!, t["--color-primary"]!)).toBeGreaterThanOrEqual(4.5);
  });
});
```

把现有 `parseBlock` 的声明解析抽成 `parseDeclarations(body: string): Tokens` 供 `themeBlock` 复用；`REQUIRED` 列表改为 daisy 变量名加 `--ms-*` 扩展变量（`--ms-overlay` / `--ms-selection` 不是 hex，不放进 hex 必填列表）。同时把 `tests/unit/ui-store.spec.ts` 的断言改为 `dataset.theme === "ms-dark"` / `"ms-light"`。

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/unit/tokens.spec.ts tests/unit/ui-store.spec.ts`
Expected: FAIL（`src/styles/app.css` 不存在；theme 仍写 `dark`）。

- [ ] **Step 3: 实现**

1. 安装依赖：`pnpm add -D tailwindcss@4 @tailwindcss/vite@4 daisyui@5`。
2. `vite.config.ts`：`import tailwindcss from "@tailwindcss/vite";`，`plugins: [vue(), tailwindcss()]`。
3. 新建 `src/styles/app.css`：

```css
@import "tailwindcss";

@plugin "daisyui" {
  themes: false;
  logs: false;
}

@plugin "daisyui/theme" {
  name: "ms-dark";
  default: true;
  prefersdark: false;
  color-scheme: dark;
  /* 必填 19 个变量：base-100/200/300、base-content、primary(-content)、secondary(-content)、
     accent(-content)、neutral(-content)、info(-content)、success(-content)、warning(-content)、error(-content) */
  /* 取值来自 spec §6.2；额外变量用 --ms- 前缀：--ms-surface-3、--ms-line、--ms-line-strong、
     --ms-muted、--ms-faint、--ms-accent-hover、--ms-danger-hover、
     --ms-focus、--ms-grid、--ms-overlay、--ms-selection、--ms-sprocket */
  --radius-selector: 0.125rem;
  --radius-field: 0.125rem;
  --radius-box: 0.125rem;
  --size-selector: 0.25rem;
  --size-field: 0.25rem;
  --border: 1px;
  --depth: 0;
  --noise: 0;
}

@plugin "daisyui/theme" {
  name: "ms-light";
  default: false;
  prefersdark: false;
  color-scheme: light;
  /* 同样的变量集合，取值来自 spec §6.2 浅色列 */
}
```

映射：`base-100←--bg`、`base-200←--surface-1`、`base-300←--surface-2`、`base-content←--text`、`primary←--accent`、`primary-content←--accent-ink`、`info/success/warning/error←--info/--success/--warning/--danger`、`neutral←--surface-3`、`accent←--success`。

4. `src/styles/tokens.css`：删除两套颜色字面量，改为 `:root` 下的别名（字体、字号、间距、圆角、尺寸变量保留）：

```css
:root {
  --bg: var(--color-base-100);
  --surface-1: var(--color-base-200);
  --surface-2: var(--color-base-300);
  --surface-3: var(--ms-surface-3);
  --line: var(--ms-line);
  --line-strong: var(--ms-line-strong);
  --text: var(--color-base-content);
  --text-muted: var(--ms-muted);
  --text-faint: var(--ms-faint);
  --accent: var(--color-primary);
  --accent-hover: var(--ms-accent-hover);
  --accent-ink: var(--color-primary-content);
  --info: var(--color-info);
  --success: var(--color-success);
  --warning: var(--color-warning);
  --danger: var(--color-error);
  --danger-hover: var(--ms-danger-hover);
  --focus: var(--ms-focus);
  --overlay: var(--ms-overlay);
  --selection: var(--ms-selection);
  --sprocket: var(--ms-sprocket);
}
```

4b. 在 `app.css` 中补字体与主题工具类映射（`@theme` 生成 `font-display` / `font-sans` / `font-mono`；`@theme inline` 让 `--ms-*` 随主题变化）：

```css
@theme {
  --font-sans: "IBM Plex Sans Variable", "Noto Sans SC Variable", "Microsoft YaHei", sans-serif;
  --font-display: "Archivo Variable", "Noto Sans SC Variable", sans-serif;
  --font-mono: "IBM Plex Mono", "Sarasa Mono SC", "Noto Sans Mono CJK SC", monospace;
  --text-2xs: 11px;
  --text-2xs--line-height: 1.35;
}

@theme inline {
  --color-surface-3: var(--ms-surface-3);
  --color-line: var(--ms-line);
  --color-line-strong: var(--ms-line-strong);
  --color-muted: var(--ms-muted);
  --color-faint: var(--ms-faint);
  --color-focus: var(--ms-focus);
  --color-grid: var(--ms-grid);
}

@layer base {
  body {
    @apply bg-base-100 font-sans text-base-content;
  }
  h1, h2, h3, h4, h5, h6 {
    @apply font-display;
  }
}

@layer utilities {
  .console-grid {
    background-image:
      linear-gradient(to right, var(--ms-grid) 1px, transparent 1px),
      linear-gradient(to bottom, var(--ms-grid) 1px, transparent 1px);
    background-size: 48px 48px;
  }
}
```

注意：Tailwind 4 的 `rounded-xs` 是 2px（`0.125rem`），`rounded-sm` 是 4px；本计划统一使用 `rounded-xs`。

5. `src/main.ts`：先 `import "./styles/app.css";`，再 `tokens.css`、`base.css`。
6. `src/stores/ui.ts`：`root.dataset.theme = resolvedTheme.value === "dark" ? "ms-dark" : "ms-light";`，`root.dataset.colorScheme = resolvedTheme.value;` 不变。
7. `index.html`：`<meta name="theme-color" content="#020D15" />`。
8. 写 ADR 0012（采用 Tailwind 4 + daisyUI 5、自定义主题、保留 Reka UI、取代旧视觉决策），并在 `docs/frontend-design.md` 顶部加"视觉方向已被 ADR 0012 与本设计取代"的状态说明。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/unit/tokens.spec.ts tests/unit/ui-store.spec.ts && pnpm typecheck && pnpm build && grep -q -- "--ms-line" dist/assets/*.css`
Expected: 全部 PASS；构建成功；产物包含 `--ms-line`（证明 daisyUI 主题块保留了扩展变量；若失败，把 `--ms-*` 移到单独的 `[data-theme="ms-dark"]` / `[data-theme="ms-light"]` 块，并让 token 测试同时解析该块）。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "feat(frontend): adopt tailwind 4 and daisyui console theme" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: 表单控件换成 daisyUI（AppButton / AppInput / Field）

**Files:**
- Modify: `src/components/base/AppButton.vue`, `AppInput.vue`, `Field.vue`
- Test: `tests/component/app-button.spec.ts`（新建）、`app-input.spec.ts`、`field.spec.ts`

**Interfaces:**
- Consumes: Task 1 的 `btn`、`input`、`fieldset`、`label` 主题类。
- Produces: 三个组件 props/emits/slots 不变；AppButton 新增稳定类名 `btn` 与变体类。

- [ ] **Step 1: 写失败测试**

```ts
it("renders daisyUI variants", () => {
  const primary = mount(AppButton, { props: { variant: "primary" } });
  expect(primary.classes()).toEqual(expect.arrayContaining(["btn", "btn-primary"]));
  const danger = mount(AppButton, { props: { variant: "danger" } });
  expect(danger.classes()).toContain("btn-error");
  const ghost = mount(AppButton, { props: { variant: "ghost" } });
  expect(ghost.classes()).toContain("btn-ghost");
});

it("shows a daisyUI spinner while loading", () => {
  const w = mount(AppButton, { props: { loading: true } });
  expect(w.find(".loading-spinner").exists()).toBe(true);
  expect(w.attributes("aria-busy")).toBe("true");
});
```

在 `app-input.spec.ts` 增加 `expect(w.find(".input").exists()).toBe(true)`；在 `field.spec.ts` 增加 `expect(w.find(".fieldset").exists()).toBe(true)`。

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/app-button.spec.ts tests/component/app-input.spec.ts tests/component/field.spec.ts`
Expected: FAIL（仍是 `app-button` / `app-input__control` 旧类）。

- [ ] **Step 3: 实现**

- `AppButton` 根元素：`btn btn-sm max-sm:min-h-11`；变体类映射 `primary→btn-primary`、`secondary→`、`danger→btn-error`、`ghost→btn-ghost`；loading 时渲染 `<span class="loading loading-spinner loading-xs" aria-hidden="true" />`。保留 `disabled`、`aria-busy`。
- `AppInput`：多元素输入把 `input input-sm` 加在包裹层；内部 `<input class="grow bg-transparent outline-none">`；密码切换按钮用 `btn btn-ghost btn-xs`。保留 `focus()` 暴露、`describedBy`、`invalid`。
- `Field`：外层加 `fieldset`，`label` 元素加 daisyUI `label` 类，提示/错误 `<p class="label">`；保留 `for`/`id` 关联与 slot props。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/app-button.spec.ts tests/component/app-input.spec.ts tests/component/field.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle form controls with daisyui" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: 反馈组件换成 daisyUI（Banner / Badge / CapabilityChips / EmptyState / ErrorState / ToastHost）

**Files:**
- Modify: `src/components/base/Banner.vue`, `StatusBadge.vue`, `ReadOnlyBadge.vue`, `CapabilityChips.vue`, `EmptyState.vue`, `ErrorState.vue`, `ToastHost.vue`
- Test: `tests/component/banner.spec.ts`（新建）、`status-components.spec.ts`、`empty-error-state.spec.ts`、`toast.spec.ts`

**Interfaces:**
- Consumes: Task 1 的 `alert`、`badge`、`status`、`toast` 主题类。
- Produces: 所有 props/emits 不变；`StatusBadge` 渲染 `badge badge-outline badge-sm` + 固定变体类。

- [ ] **Step 1: 写失败测试**

```ts
it("renders a daisyUI alert for each tone", () => {
  const w = mount(Banner, { props: { tone: "warning" }, slots: { default: "注意" } });
  expect(w.classes()).toEqual(expect.arrayContaining(["alert", "alert-warning"]));
  expect(w.attributes("role")).toBe("alert");
});

it("maps every badge tone to a literal daisyUI class", () => {
  const success = mount(StatusBadge, { props: { tone: "success", label: "正常" } });
  expect(success.classes()).toContain("badge-success");
  const danger = mount(StatusBadge, { props: { tone: "danger", label: "失败" } });
  expect(danger.classes()).toContain("badge-error");
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/banner.spec.ts tests/component/status-components.spec.ts tests/component/empty-error-state.spec.ts tests/component/toast.spec.ts`
Expected: FAIL（旧类 `banner`、`status-badge` 等）。

- [ ] **Step 3: 实现**

- `Banner`：`alert` + `alert-info|alert-warning|alert-error|alert-success`，保留 role 规则（info→status，其余 alert）。
- `StatusBadge`：用**显式映射对象**（不要模板字符串拼类名）：`success:"badge-success"`、`info:"badge-info"`、`warning:"badge-warning"`、`danger:"badge-error"`、`muted:"badge-ghost"`；状态点 `<span class="status status-xs" :class="dotClass">`。保留 `data-tone`、`title`。
- `ReadOnlyBadge` 保持包装逻辑不变。
- `CapabilityChips`：每项 `badge badge-soft`，关闭态 `badge-ghost line-through`；driver 用 `font-mono text-xs`。
- `EmptyState` / `ErrorState`：细边框面板（`border border-line bg-base-200 p-6`），标题用大写显示字体；保留 `empty-state`/`error-state` hook、role 与 retry 事件。
- `ToastHost`：根 `toast toast-end toast-bottom toast-host`；每条 `alert alert-success|alert-error|alert-info`。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/banner.spec.ts tests/component/status-components.spec.ts tests/component/empty-error-state.spec.ts tests/component/toast.spec.ts && pnpm build && grep -q "badge-success" dist/assets/*.css`
Expected: PASS；构建产物包含 `.badge-success`（证明动态类未被漏扫）。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle feedback components with daisyui" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: 控制台构件（AppPanel / StatStrip / AlertBanner）与 SegmentedControl

**Files:**
- Create: `src/components/base/AppPanel.vue`, `StatStrip.vue`, `AlertBanner.vue`
- Modify: `src/components/base/SegmentedControl.vue`
- Test: `tests/component/app-panel.spec.ts`、`stat-strip.spec.ts`、`alert-banner.spec.ts`（均新建）、`segmented-control.spec.ts`（追加断言）

**Interfaces:**
- `AppPanel` props：`{ title?: string; testId?: string }`；slots：`default`、`actions`、`header`。
- `StatStrip` props：`{ items: { key: string; label: string; value: string; hint?: string; tone?: "default" | "warning" | "danger" }[] }`；每格 `data-testid="kpi-{key}"`。
- `AlertBanner` props：`{ tone?: "info" | "warning" | "danger" | "success"; title?: string }`；slots：`default`、`actions`。

- [ ] **Step 1: 写失败测试**

```ts
it("renders a 2px panel without shadows", () => {
  const w = mount(AppPanel, { props: { title: "SERVICE MATRIX" } });
  expect(w.classes()).toEqual(expect.arrayContaining(["rounded-xs", "border", "border-line"]));
  expect(w.classes()).not.toContain("shadow");
  expect(w.text()).toContain("SERVICE MATRIX");
});

it("renders every stat with its test id and value", () => {
  const w = mount(StatStrip, {
    props: { items: [{ key: "review", label: "待审核", value: "18" }, { key: "failed", label: "失败任务", value: "2", tone: "danger" }] },
  });
  expect(w.get('[data-testid="kpi-review"]').text()).toContain("18");
  expect(w.get('[data-testid="kpi-failed"]').text()).toContain("失败任务");
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/app-panel.spec.ts tests/component/stat-strip.spec.ts tests/component/alert-banner.spec.ts tests/component/segmented-control.spec.ts`
Expected: FAIL（组件不存在；SegmentedControl 仍无 `join` / `btn`）。

- [ ] **Step 3: 实现**

- `AppPanel`：`section` + `rounded-xs border border-line bg-base-200`；标题栏 `border-b border-line px-4 py-2 text-xs font-semibold uppercase tracking-[0.08em] text-muted`；`actions` 放右侧。
- `StatStrip`：`stats stats-horizontal w-full rounded-none border border-line bg-base-200`；每格 `stat` + `stat-title` / `stat-value font-mono tabular-nums` / `stat-desc`；`tone="warning|danger"` 用 `text-warning` / `text-error`。
- `AlertBanner`：`alert alert-{tone} rounded-none`，左侧 `status status-{tone}`，右侧 actions slot。
- `SegmentedControl`：容器 `join`，每个 label `join-item btn btn-sm`，选中项加 `btn-primary`；保留 radio input 与 `aria-pressed`/键盘行为、`testIdPrefix`。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/app-panel.spec.ts tests/component/stat-strip.spec.ts tests/component/alert-banner.spec.ts tests/component/segmented-control.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "feat(frontend): add console panel and stat primitives" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: 浮层视觉（Drawer / ConfirmDialog）保留 Reka 行为

**Files:**
- Modify: `src/components/base/Drawer.vue`, `ConfirmDialog.vue`
- Test: `tests/component/drawer.spec.ts`, `confirm-dialog.spec.ts`

**Interfaces:**
- Consumes: Reka UI 现有 `DialogRoot` / `AlertDialogRoot` 结构。
- Produces: props/emits 不变；根节点出现 `modal modal-open`，内容 `modal-box`。

- [ ] **Step 1: 写失败测试**

在现有测试中增加：

```ts
it("styles the drawer as a daisyUI side modal", async () => {
  const w = mount(Drawer, {
    props: { open: true, title: "扫描", description: "选择扫描方式" },
    global: { plugins: [i18n] },
  });
  expect(w.find(".modal").exists()).toBe(true);
  expect(w.find(".modal-box").exists()).toBe(true);
});
```

保留并运行现有 Esc/焦点/关闭断言。

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/drawer.spec.ts tests/component/confirm-dialog.spec.ts`
Expected: FAIL（无 `modal` / `modal-box`）。

- [ ] **Step 3: 实现**

- `Drawer`：Reka 的 Overlay/Content 外层加 `modal modal-open modal-end`；内容 `modal-box h-full max-h-none w-full max-w-md rounded-none border-l border-line`；保留标题、关闭按钮、`data-testid`。
- `ConfirmDialog`：`modal modal-open modal-middle` + `modal-box` + `modal-action`；确认/取消按钮改用 daisy `btn`（危险动作用 `btn-error`）；保留 `role="alertdialog"`、焦点初始位置与 Esc 行为。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/drawer.spec.ts tests/component/confirm-dialog.spec.ts`
Expected: PASS（含原有关闭/焦点断言）。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle overlays with reka and daisyui" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: 顶栏外壳替换侧栏（TopNav / Breadcrumbs / useNavBadges）

**Files:**
- Create: `src/components/shell/TopNav.vue`, `Breadcrumbs.vue`, `src/composables/useNavBadges.ts`
- Modify: `src/navigation.ts`, `src/components/shell/AppShell.vue`, `MobileTabBar.vue`, `UserMenu.vue`, `src/stores/ui.ts`
- Delete: `src/components/shell/SidebarNav.vue`, `TopStrip.vue`
- Test: `tests/component/top-nav.spec.ts`（新建）、`tests/component/app-shell.spec.ts`、`tests/unit/router-settings.spec.ts`、`tests/unit/ui-store.spec.ts`

**Interfaces:**
- `navigation.ts` 继续导出 `navSections: NavSection[]`（`router-settings.spec.ts` 依赖），新增 `primaryNav: NavItem[]` 与 `assetNav: NavItem[]`；`NavItem` 形状不变。
- `useNavBadges(): { reviewBadge: Ref<{count:number;tone:"warning"}|null>; planBadge: Ref<{count:number;tone:"danger"|"info"}|null>; taskBadge: Ref<{count:number;tone:"danger"|"info"}|null> }`。
- `TopNav` emits `openCommand: []`。

- [ ] **Step 1: 写失败测试**

```ts
it("renders console top navigation without a sidebar", async () => {
  const { wrapper } = await mountShell();
  expect(wrapper.find('[data-testid="top-nav"]').exists()).toBe(true);
  expect(wrapper.find(".sidebar").exists()).toBe(false);
  expect(wrapper.find('[data-testid="nav-dashboard"]').exists()).toBe(true);
  expect(wrapper.find('[data-testid="nav-review"]').exists()).toBe(true);
});

it("keeps the command trigger and shell version", async () => {
  const { wrapper } = await mountShell();
  expect(wrapper.find('[data-testid="command-trigger"]').exists()).toBe(true);
  expect(wrapper.find('[data-testid="shell-version"]').text()).toContain("0.1.0");
});
```

删除 `app-shell.spec.ts` 中的侧栏折叠/品牌尺寸断言；保留命令面板、移动底栏、登出、徽标断言。

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/top-nav.spec.ts tests/component/app-shell.spec.ts tests/unit/router-settings.spec.ts`
Expected: FAIL（无 `top-nav`，仍有 `.sidebar`）。

- [ ] **Step 3: 实现**

- `navigation.ts`：`primaryNav` = dashboard/review/plans/tasks；`assetNav` = libraries/sources；`navSections` 继续按原有三组导出。
- `useNavBadges`：把 SidebarNav 中 libraries / draft plans / failed plans / `useTaskActivity` 的查询与 computed 原样搬入。
- `TopNav`：`header data-testid="top-nav"` + `navbar`；左：brand（深色主题用 `/spider.svg`、浅色主题用 `/spider-dark.svg`，如原 `SidebarNav` 的做法）+ `app.name` + 系统状态胶囊；中：`menu menu-horizontal` 渲染 `primaryNav` + 资产 `dropdown`；右：命令按钮（保留 `data-testid="command-trigger"` 与 `kbd`）、`ScanAction`、版本（`data-testid="shell-version"`，来自 `session.version`）、设置链接、`UserMenu`。移动端隐藏中段导航。
- `Breadcrumbs`：根据 `navSections` 匹配当前路由，输出 `nav > ol`；当前页用 `route.meta.titleKey`。
- `AppShell`：移除 `SidebarNav`，改为 `<TopNav />` + `<Breadcrumbs />` + `<main id="main">`；根节点加 `console-grid` 背景；保留 skip link、`ToastHost`、`CommandPalette`、`ShortcutsDialog`、`MobileTabBar`。
- 移动端：`MobileTabBar` 保留，"更多"入口改用 daisyUI `drawer` + `menu`，容纳设置/媒体源等溢出入口。
- `ui.ts`：删除 `sidebarCollapsed`、`SIDEBAR_KEY` 与相关方法；`ui-store.spec.ts` 删除侧栏断言。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/top-nav.spec.ts tests/component/app-shell.spec.ts tests/unit/router-settings.spec.ts tests/unit/ui-store.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "feat(frontend): replace sidebar with console top navigation" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7: 顶栏扫描动作（ScanAction）

**Files:**
- Create: `src/components/shell/ScanAction.vue`
- Modify: `src/components/shell/TopNav.vue`, `src/i18n/zh-CN.json`
- Test: `tests/component/scan-action.spec.ts`（新建）、`tests/component/app-shell.spec.ts`

**Interfaces:**
- Consumes: `listLibraries`、`ScanDialog` props `{ open: boolean; library: Library }`，emits `update:open`、`started`。
- Produces: `data-testid="global-scan"` 按钮；`data-testid="scan-picker"` 下拉（多库时）。

- [ ] **Step 1: 写失败测试**

```ts
it("navigates to the wizard when no library exists", async () => {
  librariesApi.listLibraries.mockResolvedValue([]);
  const { wrapper, router } = await mountAction();
  await wrapper.get('[data-testid="global-scan"]').trigger("click");
  expect(router.currentRoute.value.name).toBe("libraryNew");
});

it("opens the scan dialog directly for a single library", async () => {
  librariesApi.listLibraries.mockResolvedValue([library]);
  const { wrapper } = await mountAction();
  await wrapper.get('[data-testid="global-scan"]').trigger("click");
  expect(wrapper.findComponent(ScanDialog).props("open")).toBe(true);
});

it("lists libraries when several exist", async () => {
  librariesApi.listLibraries.mockResolvedValue([library, { ...library, id: 2, name: "电影库" }]);
  const { wrapper } = await mountAction();
  await wrapper.get('[data-testid="global-scan"]').trigger("click");
  expect(wrapper.get('[data-testid="scan-picker"]').text()).toContain("电影库");
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/scan-action.spec.ts`
Expected: FAIL（组件不存在）。

- [ ] **Step 3: 实现**

- 查询 `listLibraries`，`pending` 时禁用按钮。
- 0 个：`router.push({ name: "libraryNew" })`。
- 1 个：设置 `target` 打开 `ScanDialog`。
- 多个：`<details class="dropdown">` + `dropdown-content menu`，每项按钮打开对应库的 `ScanDialog`。
- 新增 i18n key `shell.scan`（若 `library.scan` 已存在则复用）。
- 不实现"扫描全部"。
- 测试中的 `mountAction()` 需注入 Pinia、`VueQueryPlugin`、router 与 i18n，并 mock `@/api/libraries`。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/scan-action.spec.ts tests/component/app-shell.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "feat(frontend): add context-aware global scan action" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 8: 登录 / 初始化页换控制台面板

**Files:**
- Modify: `src/pages/LoginPage.vue`, `SetupPage.vue`, `src/styles/base.css`（auth 类）
- Test: `tests/component/login-page.spec.ts`, `setup-page.spec.ts`, `setup-page-guard.spec.ts`

**Interfaces:**
- Consumes: Task 2/3 的 `btn`、`input`、`alert`。
- Produces: 表单 id、提交行为、错误文案不变。

- [ ] **Step 1: 写失败测试**

在 `login-page.spec.ts` 增加：

```ts
it("renders the console auth panel", () => {
  const w = mountLogin();
  expect(w.find('[data-testid="auth-panel"]').exists()).toBe(true);
  expect(w.get('button[type="submit"]').classes()).toContain("btn-primary");
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/login-page.spec.ts tests/component/setup-page.spec.ts tests/component/setup-page-guard.spec.ts`
Expected: FAIL（无 `auth-panel` / `btn-primary`）。

- [ ] **Step 3: 实现**

- 两个页面外层加 `data-testid="auth-panel"`，使用 `AppPanel` 或等价细边框面板；背景加低透明度网格（`bg-[linear-gradient(...)]` 或 app.css 的 `.console-grid`）。
- 提交按钮 `btn btn-primary`；输入沿用 `Field`/`AppInput`；错误用 `AlertBanner`/`Banner`。
- 保留所有 id、`autocomplete`、提交与错误处理。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/login-page.spec.ts tests/component/setup-page.spec.ts tests/component/setup-page-guard.spec.ts && pnpm run e2e -- --update-snapshots`
Expected: PASS；`login.png` 快照更新。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle auth pages" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 9: 仪表盘 KPI 条与告警横幅

**Files:**
- Modify: `src/pages/DashboardPage.vue`, `src/i18n/zh-CN.json`
- Test: `tests/component/dashboard-page.spec.ts`

**Interfaces:**
- Consumes: `StatStrip`、`AlertBanner`、现有 `listLibraries` / `listTasks` / `listPlanSummaries`。
- Produces: `[data-testid="kpi-review|kpi-plans|kpi-running|kpi-failed|kpi-libraries"]`。

- [ ] **Step 1: 写失败测试**

```ts
it("renders five real KPI cells", async () => {
  const { wrapper } = await mountDashboard();
  expect(wrapper.get('[data-testid="kpi-review"]').text()).toContain("18");
  expect(wrapper.get('[data-testid="kpi-plans"]').text()).toContain("2");
  expect(wrapper.get('[data-testid="kpi-running"]').text()).toContain("1");
  expect(wrapper.get('[data-testid="kpi-failed"]').text()).toContain("0");
  expect(wrapper.get('[data-testid="kpi-libraries"]').text()).toContain("2");
});

it("shows a danger banner only when failed tasks exist", async () => {
  const { wrapper } = await mountDashboard({ failed: 2 });
  expect(wrapper.get('[data-testid="dashboard-alert"]').classes()).toContain("alert-error");
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/dashboard-page.spec.ts`
Expected: FAIL（无 KPI test id）。

- [ ] **Step 3: 实现**

- 在仪表盘顶部渲染 `AlertBanner`（失败任务 > 0 时 `tone="danger"`；否则不渲染）。
- 用 `StatStrip` 渲染五格：待审核、待确认计划、运行中任务、失败任务、媒体库总数；值来自现有 computed，未加载时显示 `t("common.loading")`，出错显示 `t("common.notAvailable")`。
- 不新增接口、不展示示例数字。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/dashboard-page.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "feat(frontend): add dashboard kpi strip and alert banner" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 10: 仪表盘媒体库矩阵、右栏与底部任务标签

**Files:**
- Modify: `src/pages/DashboardPage.vue`, `src/i18n/zh-CN.json`
- Test: `tests/component/dashboard-page.spec.ts`

**Interfaces:**
- Produces: `[data-testid="library-matrix"]`、`[data-testid="dashboard-queue"]`、`[data-testid="dashboard-progress"]`、`[data-testid="dashboard-tabs"]`。
- 数据口径：矩阵列 = 名称、类型、来源、单集数（`stats.episodes`）、待审核（`stats.review_pending`）、可写性（`effective_writable`）；状态由可写性与待审核数派生。

- [ ] **Step 1: 写失败测试**

```ts
it("renders the library matrix with real fields", async () => {
  const { wrapper } = await mountDashboard();
  const matrix = wrapper.get('[data-testid="library-matrix"]');
  expect(matrix.get("table").classes()).toEqual(expect.arrayContaining(["table", "table-sm"]));
  expect(matrix.text()).toContain("剧集库");
  expect(matrix.text()).toContain("20");
});

it("renders task tabs from real task lists", async () => {
  const { wrapper } = await mountDashboard();
  const tabs = wrapper.get('[data-testid="dashboard-tabs"]');
  expect(tabs.text()).toContain(t("dashboard.recentTasks"));
  expect(tabs.text()).toContain(t("dashboard.failedTasks"));
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/dashboard-page.spec.ts`
Expected: FAIL（无矩阵/标签 test id）。

- [ ] **Step 3: 实现**

- 左主面板：`AppPanel` + `overflow-x-auto` + `table table-sm`；行保留 `data-testid="dashboard-library-row-{id}"`。
- 右栏：待处理队列（现有 `queueRows`）、运行任务进度（若首个运行任务有真实进度值则 `radial-progress`；否则 `status` 点 + 数量，禁止编造百分比）、最近草稿计划。
- 底部：`tabs tabs-border` 两个标签「任务流水 / 失败任务」，分别用 `listTasks({ page_size: 5 })` 与 `listTasks({ status: "failed", page_size: 5 })`；行 `task-row-{id}` 保留。
- 所有行可点击跳转；保留扫描与抽屉行为。
- 首屏只做一次编排式入场（淡入 + 轻微上移），`prefers-reduced-motion` 下禁用。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/dashboard-page.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): rebuild dashboard matrix and activity panels" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 11: 媒体库列表改为矩阵表

**Files:**
- Modify: `src/pages/LibrariesPage.vue`, `src/i18n/zh-CN.json`
- Test: `tests/component/libraries-page.spec.ts`

**Interfaces:**
- Produces: 行 `data-testid="library-row-{id}"`（与 e2e `libraryRow()` 匹配）；保留 `data-testid="library-view-{id}"` 与删除行为。
- 明确不做：筛选、搜索、视图切换、新 URL 状态。

- [ ] **Step 1: 写失败测试**

```ts
it("renders libraries as a console matrix", async () => {
  const { wrapper } = await mountPage();
  const row = wrapper.get('[data-testid="library-row-10"]');
  expect(row.element.tagName).toBe("TR");
  expect(wrapper.get("table").classes()).toEqual(expect.arrayContaining(["table", "table-sm"]));
  expect(wrapper.text()).toContain("剧集库");
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/libraries-page.spec.ts`
Expected: FAIL（当前是 `library-card-10` 的卡片）。

- [ ] **Step 3: 实现**

- 把卡片网格换成 `AppPanel` + `overflow-x-auto` + `table table-sm`；列为名称/类型/来源/单集/待审核/可写性/操作。
- 保留查看、扫描、删除按钮与确认对话框；`library-view-{id}` 不变。
- 移动端允许表格横向滚动；页面本身不得横向溢出。
- 分页沿用 `join` + `btn`（daisyUI pagination 即 join 结构），保留每页数量与 URL 同步。
- 不加任何新筛选/视图控件。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/libraries-page.spec.ts && pnpm run e2e -- --update-snapshots`
Expected: PASS；e2e 的 `libraryRow()` 命中新行。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): render libraries as console matrix" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 12: 媒体库详情与六个页签

**Files:**
- Modify: `src/pages/LibraryDetailPage.vue`, `src/components/libraries/LibraryTabs.vue`, `SeriesTable.vue`, `LibrarySettingsDrawer.vue`
- Test: `tests/component/library-detail-page.spec.ts`, `library-tabs.spec.ts`, `library-settings-drawer.spec.ts`

**Interfaces:**
- 保留六个页签 `overview/series/exclusions/templates/plans/danger` 与 `?tab=` 契约；保留 `.data-table--cards` hook。

- [ ] **Step 1: 写失败测试**

```ts
it("keeps six tabs and daisyUI tab styling", () => {
  const w = mount(LibraryTabs, { props: { modelValue: "series" } });
  expect(w.findAll('[role="tab"]')).toHaveLength(6);
  expect(w.get('[role="tablist"]').classes()).toContain("tabs");
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/library-detail-page.spec.ts tests/component/library-tabs.spec.ts tests/component/library-settings-drawer.spec.ts`
Expected: FAIL（旧页签类，无 `role="tablist"`）。

- [ ] **Step 3: 实现**

- `LibraryTabs`：`tabs tabs-border`，每项 `role="tab"`、`aria-selected`、`data-testid` 保留；六个页签不合并。
- 详情页：标题区 + 面包屑 + `AppPanel` 分区；表格加 `table table-sm` 但保留 `.data-table--cards`；设置抽屉沿用 Task 5 的 Drawer。
- 所有 `?tab=` 同步、扫描、危险区确认行为不变。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/library-detail-page.spec.ts tests/component/library-tabs.spec.ts tests/component/library-settings-drawer.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle library detail and tabs" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 13: 媒体库向导步骤

**Files:**
- Modify: `src/pages/LibraryWizardPage.vue`
- Test: `tests/component/library-wizard-page.spec.ts`

**Interfaces:**
- 保留步骤顺序、校验、提交与所有 `data-testid`。

- [ ] **Step 1: 写失败测试**

```ts
it("renders daisyUI steps", async () => {
  const { wrapper } = await mountWizard();
  expect(wrapper.get('[data-testid="wizard-steps"]').classes()).toContain("steps");
  expect(wrapper.findAll(".step").length).toBeGreaterThanOrEqual(3);
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/library-wizard-page.spec.ts`
Expected: FAIL（无 `steps`）。

- [ ] **Step 3: 实现**

- 用 `steps` + `step step-primary` 渲染当前进度；当前步骤之后的步骤无颜色类。
- 表单面板用 `AppPanel`；按钮沿用 daisy `btn`；保留所有输入 id 与校验文案。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/library-wizard-page.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle library wizard steps" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 14: 媒体源页面、表单抽屉与预检对话框

**Files:**
- Modify: `src/pages/SourcesPage.vue`, `src/components/sources/SourceFormDrawer.vue`, `PreflightDialog.vue`
- Test: `tests/component/sources-page.spec.ts`, `source-form-drawer.spec.ts`, `preflight-dialog.spec.ts`

**Interfaces:**
- 保留 `source-row-{id}`、表单字段 test id、预检路径与结果。

- [ ] **Step 1: 写失败测试**

```ts
it("renders the sources matrix", async () => {
  const { wrapper } = await mountSources();
  expect(wrapper.get("table").classes()).toEqual(expect.arrayContaining(["table", "table-sm"]));
  expect(wrapper.find('[data-testid="source-row-1"]').exists()).toBe(true);
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/source-form-drawer.spec.ts tests/component/preflight-dialog.spec.ts`
Expected: FAIL（无 daisyUI table 类）。

- [ ] **Step 3: 实现**

- 列表改 `table table-sm`；能力标签沿用 `CapabilityChips`（Task 3）；测试连接/预检按钮用 `btn btn-sm`。
- 抽屉与弹窗沿用 Task 5；字段沿用 Task 2；原生 `select` / `textarea` 用 daisyUI `select` / `textarea` 类。
- 保留所有 `data-testid`、错误文案与禁用原因。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/source-form-drawer.spec.ts tests/component/preflight-dialog.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle sources and preflight" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 15: 审核工作台框架、队列与筛选

**Files:**
- Modify: `src/pages/ReviewPage.vue`, `ReviewEntryPage.vue`, `src/components/media/ReviewQueue.vue`, `ReviewStateFilter.vue`, `ReviewSelectionStrip.vue`
- Test: `tests/component/review-page.spec.ts`, `review-queue.spec.ts`, `review-selection-strip.spec.ts`, `review-entry-page.spec.ts`

**Interfaces:**
- 保留 `.review__grid`、`.review-state-filter` hook 与所有 `data-testid`；保留 `?state=` 同步。

- [ ] **Step 1: 写失败测试**

```ts
it("keeps the review grid hooks and daisyUI queue controls", async () => {
  const { wrapper } = await mountReview();
  expect(wrapper.find(".review__grid").exists()).toBe(true);
  expect(wrapper.find(".review-state-filter").exists()).toBe(true);
  expect(wrapper.get('[data-testid="review-root"]').classes()).toContain("review--detail-open");
});
```

同时断言筛选按钮为 `btn btn-sm`。

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/review-page.spec.ts tests/component/review-queue.spec.ts tests/component/review-selection-strip.spec.ts tests/component/review-entry-page.spec.ts`
Expected: FAIL（旧筛选类，无 `btn`）。

- [ ] **Step 3: 实现**

- 三栏 `.review__grid` 保留，用 Tailwind grid 重写列宽（细边框面板，无阴影）。
- 队列筛选按钮 `btn btn-sm`，选中 `btn-primary`；保留数量与 `aria-pressed`。
- 批量选择条用 `AppPanel` + `btn`；保留全部选择逻辑与键盘行为。
- 详情打开时 `review--detail-open` 仍加在 `[data-testid="review-root"]`。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/review-page.spec.ts tests/component/review-queue.spec.ts tests/component/review-selection-strip.spec.ts tests/component/review-entry-page.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle review workspace frame" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 16: 审核接触印相与详情面板

**Files:**
- Modify: `src/components/media/SeasonBlock.vue`, `SeriesRow.vue`, `CandidatePanel.vue`, `CandidateCard.vue`, `FileTable.vue`, `SeriesDetailPanel.vue`, `ConfidenceMeter.vue`, `MatchStatePill.vue`, `PosterFrame.vue`
- Test: `tests/component/season-block.spec.ts`, `series-row.spec.ts`, `candidate-panel.spec.ts`, `file-table.spec.ts`, `confidence-meter.spec.ts`, `review-page.spec.ts`

**Interfaces:**
- 保留 `series-row-{id}`、`series-select-{id}`、`candidate-card-{id}`、`series-table-row-{id}` 等 e2e 依赖的 test id。

- [ ] **Step 1: 写失败测试**

```ts
it("renders the contact sheet with a selected amber edge", async () => {
  const { wrapper } = await mountReview();
  const selected = wrapper.get('[data-testid="series-row-1"]');
  expect(selected.classes()).toContain("ring-1");
  expect(wrapper.find('[data-testid="candidate-card-1"]').classes()).toContain("card");
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/season-block.spec.ts tests/component/series-row.spec.ts tests/component/candidate-panel.spec.ts tests/component/file-table.spec.ts tests/component/confidence-meter.spec.ts tests/component/review-page.spec.ts`
Expected: FAIL（旧类，无 `ring-1`/`card`）。

- [ ] **Step 3: 实现**

- 接触印相保留缩略图网格与 `PosterFrame` 语义；选中行用 `ring-1 ring-primary` 或 `border-l-2 border-primary`，不用阴影。
- 候选卡用 `card border border-line bg-base-200`；置信度用 `radial-progress` 或 `progress`，数值来自真实字段。
- 详情面板用 `AppPanel`；文件表用 `table table-sm`，路径用 `font-mono break-all`。
- 保留「显影」入场动效，尊重 `prefers-reduced-motion`。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/season-block.spec.ts tests/component/series-row.spec.ts tests/component/candidate-panel.spec.ts tests/component/file-table.spec.ts tests/component/confidence-meter.spec.ts tests/component/review-page.spec.ts && pnpm run e2e -- --update-snapshots`
Expected: PASS；`review.png` 更新。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle review contact sheet and detail" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 17: 计划列表

**Files:**
- Modify: `src/pages/PlansPage.vue`, `src/components/plans/PlanSummaryBar.vue`, `PlanCreateDialog.vue`
- Test: `tests/component/plans-page.spec.ts`, `plan-create-dialog.spec.ts`, `plan-summary-bar.spec.ts`

**Interfaces:**
- 保留 `plan-row-{id}`、`.data-table--cards` hook、创建与跳转行为。

- [ ] **Step 1: 写失败测试**

```ts
it("renders plans in the console table", async () => {
  const { wrapper } = await mountPlans();
  expect(wrapper.get("table").classes()).toEqual(expect.arrayContaining(["table", "table-sm"]));
  expect(wrapper.find('[data-testid="plan-row-1"]').exists()).toBe(true);
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/plans-page.spec.ts tests/component/plan-create-dialog.spec.ts tests/component/plan-summary-bar.spec.ts`
Expected: FAIL（旧表格类）。

- [ ] **Step 3: 实现**

- 页面头部 + `AppPanel` + `table table-sm`；保留 `.data-table--cards`；状态用 `StatusBadge`。
- 创建对话框沿用 Task 5 的 modal；摘要条用 `StatStrip` 或紧凑 `stats`。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/plans-page.spec.ts tests/component/plan-create-dialog.spec.ts tests/component/plan-summary-bar.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle plans list" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 18: 计划详情、账本与操作栏

**Files:**
- Modify: `src/pages/PlanDetailPage.vue`, `src/components/plans/PlanLedger.vue`, `LedgerRow.vue`, `PlanActionBar.vue`, `ConfirmArm.vue`, `PlanTaskStrip.vue`, `SeriesSidecars.vue`, `SidecarChips.vue`
- Test: `tests/component/plan-detail-page.spec.ts`, `plan-ledger.spec.ts`, `plan-action-bar.spec.ts`, `confirm-arm.spec.ts`, `plan-task-strip.spec.ts`

**Interfaces:**
- 保留 `plan-ledger` test id、`.data-table--cards` hook、确认/撤销两步行为（`ConfirmArm`）。

- [ ] **Step 1: 写失败测试**

```ts
it("keeps the ledger semantics with console styling", async () => {
  const { wrapper } = await mountPlanDetail();
  const ledger = wrapper.get('[data-testid="plan-ledger"]');
  expect(ledger.text()).toContain("执行前");
  expect(ledger.text()).toContain("执行后");
  expect(ledger.classes()).toEqual(expect.arrayContaining(["rounded-xs", "border", "border-line"]));
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/plan-detail-page.spec.ts tests/component/plan-ledger.spec.ts tests/component/plan-action-bar.spec.ts tests/component/confirm-arm.spec.ts tests/component/plan-task-strip.spec.ts`
Expected: FAIL（无 daisyUI 面板类）。

- [ ] **Step 3: 实现**

- 摘要用 `StatStrip`；账本用细边框面板 + 表格；危险动作（执行/撤销）保持非默认焦点，确认用 `ConfirmArm` + `btn-error`。
- 底部操作栏固定时用 `border-t border-line bg-base-100/95 backdrop-blur`，不做柔和阴影。
- 侧车产物用 `badge badge-outline`；任务条用 `progress`。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/plan-detail-page.spec.ts tests/component/plan-ledger.spec.ts tests/component/plan-action-bar.spec.ts tests/component/confirm-arm.spec.ts tests/component/plan-task-strip.spec.ts && pnpm run e2e -- --update-snapshots`
Expected: PASS；`plan-ledger.png` 更新。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle plan ledger and action bar" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 19: 任务中心、任务抽屉与进度

**Files:**
- Modify: `src/pages/TasksPage.vue`, `src/components/tasks/TaskDrawer.vue`, `TaskProgress.vue`, `src/components/shell/ActivityPill.vue`
- Test: `tests/component/tasks-page.spec.ts`, `task-progress.spec.ts`, `task-drawer.spec.ts`, `activity-pill.spec.ts`

**Interfaces:**
- 保留 `task-row-{id}`、`data-testid="activity-pill"`、抽屉与取消/重试行为。

- [ ] **Step 1: 写失败测试**

```ts
it("uses daisyUI progress for determinate tasks", () => {
  const w = mount(TaskProgress, {
    props: { progress: 42, status: "running" },
    global: { plugins: [i18n] },
  });
  expect(w.find(".progress").exists()).toBe(true);
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/task-progress.spec.ts tests/component/task-drawer.spec.ts tests/component/activity-pill.spec.ts`
Expected: FAIL（旧进度类）。

- [ ] **Step 3: 实现**

- 任务表 `table table-sm`；`TaskProgress` 确定值用 `progress progress-primary`，不确定值用 `loading loading-dots` 与 `aria-label`。
- 抽屉沿用 Task 5；状态用 `StatusBadge`；活动胶囊用 `status` 点 + `badge`。
- 保留所有轮询、SSE、取消/重试行为。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/task-progress.spec.ts tests/component/task-drawer.spec.ts tests/component/activity-pill.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle tasks center and drawer" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 20: 设置页框架与外观设置

**Files:**
- Modify: `src/pages/SettingsPage.vue`, `src/components/settings/SettingsSection.vue`, `AppearanceSettings.vue`
- Test: `tests/component/settings-page.spec.ts`、`tests/component/appearance-settings.spec.ts`（新建）、`tests/unit/ui-store.spec.ts`

**Interfaces:**
- 保留 `AppearanceSettings` 的 `themePreference` 值与 `ui.setTheme` 调用；主题属性仍为 `ms-dark`/`ms-light`。

- [ ] **Step 1: 写失败测试**

```ts
it("uses an in-page anchor nav instead of a sidebar", () => {
  const w = mountSettings();
  expect(w.find('[data-testid="settings-nav"]').exists()).toBe(true);
  expect(w.find(".sidebar").exists()).toBe(false);
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/settings-page.spec.ts tests/component/appearance-settings.spec.ts tests/unit/ui-store.spec.ts`
Expected: FAIL（无 `settings-nav`；`appearance-settings.spec.ts` 不存在）。

- [ ] **Step 3: 实现**

- 设置页：左侧页内锚点导航（`menu`，非侧栏）+ 右侧 `AppPanel` 分区；保存条固定底部。
- `AppearanceSettings`：主题选择用 `join`/`radio`，密度用 `SegmentedControl`；不改变偏好存储值。
- `SettingsSection`：标题大写、细边框、无阴影。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/settings-page.spec.ts tests/component/appearance-settings.spec.ts tests/unit/ui-store.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle settings frame and appearance" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 21: 设置表单（账号 / 元数据源 / 代理 / 缓存 / 系统）

**Files:**
- Modify: `src/components/settings/AccountSettings.vue`, `ProviderSettingsForm.vue`, `ProxySettingsForm.vue`, `CacheSettings.vue`, `SystemSettings.vue`, `SecretField.vue`
- Test: 对应的组件测试

**Interfaces:**
- 保留所有表单字段 name/id、保存/校验/密钥遮罩行为。

- [ ] **Step 1: 写失败测试**

```ts
it("renders daisyUI fields and buttons", () => {
  const w = mount(SecretField, { props: { modelValue: "", label: "API Key" } });
  expect(w.find(".input").exists()).toBe(true);
  expect(w.find(".btn").exists()).toBe(true);
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/provider-settings.spec.ts tests/component/cache-settings.spec.ts`
Expected: FAIL（旧输入类）。

- [ ] **Step 3: 实现**

- 所有输入沿用 Task 2 的 `Field`/`AppInput`；布尔开关用 daisyUI `toggle`；原生 `select` / `textarea` 用 `select` / `textarea`；保存按钮 `btn btn-primary`；危险按钮 `btn-error`。
- 密钥字段保留遮罩/显示切换；系统信息用表格。
- 不改变任何保存逻辑、校验或 i18n 文案。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/provider-settings.spec.ts tests/component/cache-settings.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle settings forms" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 22: 开发令牌页与不可用页

**Files:**
- Modify: `src/pages/DevTokensPage.vue`, `src/pages/UnavailablePage.vue`
- Test: `tests/component/dev-tokens-page.spec.ts`, `tests/component/unavailable-page.spec.ts`, `unavailable-page-branches.spec.ts`

**Interfaces:**
- DevTokens 的主题预览面板必须使用 `data-theme="ms-dark"` / `"ms-light"`。

- [ ] **Step 1: 写失败测试**

```ts
it("previews both console themes", () => {
  const w = mount(DevTokensPage);
  expect(w.find('[data-theme="ms-dark"]').exists()).toBe(true);
  expect(w.find('[data-theme="ms-light"]').exists()).toBe(true);
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm test tests/component/dev-tokens-page.spec.ts tests/component/unavailable-page.spec.ts tests/component/unavailable-page-branches.spec.ts`
Expected: FAIL（仍是 `data-theme="dark"`）。

- [ ] **Step 3: 实现**

- DevTokens：预览面板改 `ms-*`；色块使用新变量；表格用 `table table-sm`。
- Unavailable：`AppPanel` + `status` 图标；保留所有分支文案与重试行为。

- [ ] **Step 4: 运行确认通过**

Run: `pnpm test tests/component/dev-tokens-page.spec.ts tests/component/unavailable-page.spec.ts tests/component/unavailable-page-branches.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "refactor(frontend): restyle dev tokens and unavailable pages" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 23: 清理旧样式、补控制台截图、全量验收

**Files:**
- Modify: `src/styles/base.css`, `src/main.ts`, `tests/e2e/assets.spec.ts`
- Delete: `src/styles/tokens.css`
- Modify: `docs/superpowers/specs/2026-11-30-retro-futurist-redesign-design.md`（状态改为已实现）
- Test: 全量

**Interfaces:**
- 保留 `.data-table--cards`、`.relative-time`、`.toast-host`、`.review__grid`、`.review-state-filter` hook。
- 新增 e2e 截图：`dashboard.png`、`libraries.png`、`settings.png`。

- [ ] **Step 1: 写失败测试**

在 `tests/e2e/assets.spec.ts` 的 "asset flow" 之后新增：

```ts
test("console snapshots", async ({ page }) => {
  await login(page, "admin", "password123");
  await expect(page).toHaveScreenshot("dashboard.png", screenshotOptions(page));
  await page.goto("/libraries");
  await expect(page).toHaveScreenshot("libraries.png", screenshotOptions(page));
  await page.goto("/settings");
  await expect(page).toHaveScreenshot("settings.png", screenshotOptions(page));

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/libraries");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth),
  ).toBe(true);
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm run e2e -- tests/e2e/assets.spec.ts`
Expected: FAIL（`console snapshots` 缺少三张新快照）。

- [ ] **Step 3: 实现**

1. 删除 `tokens.css`，从 `main.ts` 移除导入；确认没有对已删除 tokens 变量的引用：运行 `grep -rn "var(--bg\|var(--surface\|var(--text\|var(--line\|var(--accent\|var(--danger\|var(--focus\|var(--sprocket" src`，保留的定制 CSS 改用 daisy 的 `--color-*` 或 Tailwind 工具类。
2. `base.css` 只保留：全局盒模型/body/标题/链接/焦点/选择/sr-only/reduced-motion、`.data-table--cards` 响应式规则（视觉可换成 daisy 变量）、`.skip-link`、`.auth-*` 中仍被使用的部分。
3. 把 `.data-table--cards` 的颜色/边框换成 daisy 变量，行为不变。
4. 运行 `pnpm format` 统一格式；再运行 `pnpm run e2e -- tests/e2e/assets.spec.ts --update-snapshots` 生成三张新截图并更新旧截图（若 `assets.spec.ts` 没有现成的 `login` 辅助函数，按现有登录步骤内联）。
5. 更新设计文档状态为"已实现"。

- [ ] **Step 4: 全量验证**

Run:
```bash
pnpm format:check
pnpm lint
pnpm typecheck
pnpm test
pnpm build
pnpm check:bundle
pnpm e2e
```
Expected: 全部通过；首屏 ≤250KB；审核/计划 ≤80KB；axe 0 serious/critical；三张新截图通过。

人工核对（深浅主题 × 1440/1024/390）：无横向溢出、焦点可见、危险动作非默认焦点、无示例数据；Tab 顺序为跳过链接 → 品牌 → 导航 → 搜索 → 页面主操作 → 主内容。

- [ ] **Step 5: 提交**

```bash
git add -A
git commit -m "chore(frontend): finish console migration and remove legacy styles" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Slice Gates

- **S0（Task 1–7）**：`pnpm typecheck && pnpm lint && pnpm test && pnpm build && pnpm check:bundle && pnpm run e2e -- --update-snapshots`（主题换色会让旧截图全部变化，此门统一接受一次）。
- **S1（Task 8）**：上一组 + `pnpm run e2e -- --update-snapshots`。
- **S2（Task 9–10）**：上一组 + 仪表盘人工核对。
- **S3（Task 11–14）**：上一组 + e2e。
- **S4（Task 15–16）**：上一组 + review 快照。
- **S5（Task 17–18）**：上一组 + plan-ledger 快照。
- **S6（Task 19–23）**：全量验收。
