# 前端样式层：Tailwind CSS 4 + daisyUI 5 与自定义控制台主题

**Status**: accepted

技术栈仍是 Vue 3 + TypeScript + Vite；本 ADR 只改样式层。前端原本使用自建设计系统与 74 个 SFC scoped CSS，`docs/frontend-design.md` 明确拒绝视觉 UI 组件库。2026-11-30 决定把视觉方向切换为参考图定义的 Retro-Futurism 管理控制台，同时用 Tailwind CSS 4 + daisyUI 5 降低手写样式的维护成本。

## Considered Options

- **继续自建 scoped CSS + 设计 token**：视觉最可控，但 74 个样式块重复实现按钮、徽标、表格、抽屉等结构，新增界面成本高。
- **Element Plus / Naive UI 等有视觉的组件库**：出表单最快，但默认皮肤会把产品做成通用后台，且难以贴合参考图的高密度控制台语言。
- **Tailwind CSS 4 + daisyUI 5（选定）**：daisyUI 提供结构类与可访问性约定，视觉由自定义主题和少量工具类控制；Tailwind 4 用 CSS-first 配置，无 `tailwind.config.js`。

## Decision

- 采用 Tailwind CSS 4（`@tailwindcss/vite`）与 daisyUI 5（纯 CSS，无 JS）。
- 自定义主题 `ms-dark` / `ms-light`，名称用于 `<html data-theme>`；品牌琥珀保留为主操作色。
- 保留 Reka UI 负责 Dialog / Drawer / CommandPalette / ShortcutsDialog 的焦点与键盘行为。
- 保留现有组件公开 API（props、emits、slots）与 `data-testid`；按切片迁移，期间应用始终可发布。
- 本 ADR 取代 `docs/frontend-design.md` §0.1-2、§4、§6 样式行、§13 D1 的视觉决策；信息架构、接口契约与验收部分继续有效。

## Consequences

- 设计 token 集中在 `src/styles/app.css`；`src/styles/tokens.css` 逐步退场，最终删除。
- 构建新增 Tailwind 与 daisyUI 依赖；daisyUI 不产生运行时代码，首屏 JS 预算不变。
- 视觉回归由 Playwright 截图与 axe 扫描守护；组件测试通过 `data-testid` 保持稳定。
- 复杂定制（接触印相、账本网格、编排动效）可保留少量 scoped CSS。
