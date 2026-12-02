# 前端重构设计：Retro-Futurism 控制台

| 项 | 内容 |
| --- | --- |
| 日期 | 2026-11-30 |
| 状态 | 已实现（2026-11-30；审核/计划构图与剩余组件收尾见 `2026-11-30-console-completion-design.md`） |
| 取代 | `docs/frontend-design.md` 的视觉方向（§0.1-2、§4、§6 样式行、§13 D1） |
| 新增决策 | ADR 0012：采用 Tailwind CSS 4 + daisyUI 5，自定义主题 |
| 术语 | [`GLOSSARY.md`](../../../GLOSSARY.md) |
| 视觉参考 | <https://img.daisyui.com/images/blueprint/lg/front-end-skill.png> |
| 范围 | 前端表现层与外壳；不含后端、API、领域逻辑改动 |

---

## 1. 意图与动机

前端已经是 Vue 3.5 + TypeScript + Vite 8。这次重构不改框架，改的是**样式层与外壳**：

- 把 74 个 SFC 里的手写 scoped CSS 迁移到 **Tailwind CSS 4 + daisyUI 5**，降低样式维护成本，统一组件语言。
- 视觉与外壳从"暗房接触印相"（左侧栏 + 顶部状态条）切换为参考图的 **Retro-Futurism 管理控制台**（顶部通栏 + 面包屑 + KPI 数字条 + 面板矩阵）。
- 产品信息架构、领域术语和行为保持不变；只有外壳导航由侧栏改为顶栏，这一项已单独批准。

成功的样子：全部页面使用同一套控制台视觉与构件；未迁移的旧样式在过程中不阻塞发布；迁移完成后 `tokens.css` 的历史变量与 74 个 scoped 样式块基本清空，仅保留无法用工具类表达的少数复杂定制。

## 2. 目标、非目标、反目标

**目标**

1. 全部 16 个页面与 81 个组件切换到新视觉；仪表盘严格复刻参考图的构图。
2. 用 Tailwind 工具类 + daisyUI 组件承载样式，设计 token 继续作为唯一真源。
3. 每一片迁移完成后应用始终可发布、可测试。
4. 保留现有行为、可访问性、i18n 与测试契约。

**非目标**

- 不新增产品功能，不改后端与 OpenAPI 契约。
- 不更换 Vue / Vite / Pinia / Vue Query / vue-i18n / Reka UI。
- 不做媒体播放器、多用户后台、文件管理器。
- 不为了凑参考图而展示后端不存在的指标。

**反目标（即使技术上完成也算失败）**

- 出现示例数字、假按钮或伪造能力。
- 为了 daisyUI 默认皮肤牺牲品牌信息密度，界面变成任意一个后台模板。
- 新旧两套视觉长期并存、无法收尾。
- 所有页面机械复制 KPI 条，把设置页也做成仪表盘。
- 测试被放宽或删除来"通过"重构。

## 3. 约束

- **技术**：Tailwind CSS 4（CSS-first，`@tailwindcss/vite`）、daisyUI 5；Vue 3.5、Vite 8、Node ≥ 22.12、pnpm。
- **行为层**：daisyUI 是纯 CSS 库，Dialog / Drawer / CommandPalette / ShortcutsDialog 的焦点与键盘行为继续由 Reka UI 承担。
- **品牌**：spider 标志与琥珀 `#E2A24C` 保持不变；品牌规范见 `branding/media-scraper-guidelines.md`。
- **质量门槛**：116 个单元/组件测试、Playwright e2e、axe（serious/critical 为 0）、首屏 JS gzip ≤ 250KB、审核页/计划详情各 ≤ 80KB。
- **现有约定**：258 个 `data-testid` 保留；中文文案走 i18n key；深浅主题并存；密度 `compact` / `comfortable` 保留。

## 4. 现状基线

| 项 | 现状 |
| --- | --- |
| 框架 | Vue 3.5 + TS 5.9 + Vite 8 |
| 组件 | 81 个 `.vue`，其中 74 个带 scoped `<style>` |
| 全局样式 | `src/styles/tokens.css`（116 行）+ `src/styles/base.css`（162 行） |
| 外壳 | 232px 左侧栏（可折叠至 64px）+ 48px 顶部条；移动端底栏 |
| 导航 | 7 个入口，分 3 组：工作台/审核/计划/任务、媒体库/媒体源、设置 |
| 行为原语 | Reka UI（Drawer、ConfirmDialog、CommandPalette、ShortcutsDialog） |
| 测试 | 116 个 unit/component，2 个 e2e 文件，3 张视觉快照，axe 扫描 |
| 仪表盘真实数据 | 待审核数、待确认计划、运行中任务、失败任务、媒体库、媒体源 |

## 5. 方案与取舍

### 5.1 整体迁移方式

| 方案 | 取舍 | 结论 |
| --- | --- | --- |
| A. 一次性重写全部页面 | 一步到位，但无法逐片验证，回归风险最大 | 否决 |
| B. 保留封装与行为，按域切片迁移 | 每片可发布、可回滚；需要短期新旧样式共存 | **选定** |
| C. 平行新建一套前端再切换 | 两套代码长期分叉，切换成本高 | 否决 |

### 5.2 样式层

| 方案 | 取舍 | 结论 |
| --- | --- | --- |
| A. 只用 Tailwind 工具类 | 灵活，但表格、模态、抽屉等重复结构仍需自建 | 否决 |
| B. daisyUI 默认主题 + 默认皮肤 | 最快，但会把产品做成通用后台，违背品牌 | 否决 |
| C. Tailwind 工具类 + daisyUI 组件 + 自定义主题 | 结构与状态类复用 daisyUI，视觉由主题和少量工具类控制 | **选定** |

### 5.3 行为层

| 方案 | 取舍 | 结论 |
| --- | --- | --- |
| A. 用 daisyUI 纯 CSS 组件自己补 JS | 依赖更少，但焦点管理与 a11y 需重写 | 否决 |
| B. 保留 Reka UI，daisyUI 只负责视觉 | 行为不回退，迁移聚焦样式 | **选定** |

### 5.4 迁移期样式共存

选定做法：Tailwind 4 `@theme` + daisyUI 自定义主题（`ms-dark` / `ms-light`）作为真源；把旧变量 `--bg/--surface-*/--line/--text*/--accent/...` 定义成新主题变量的别名，未迁移页面继续读取旧变量。每迁完一个切片，删除该切片对应的 scoped CSS；收尾时移除别名。

## 6. 视觉系统

### 6.1 参考图 → 产品映射

| 参考图元素 | 本产品对应 |
| --- | --- |
| 顶栏：品牌舱 + 系统状态 + 搜索 + 环境/版本 + 主操作 | spider 标志 + 任务健康状态 + `⌘K` 命令面板 + 版本/写入模式 + 扫描主操作 |
| 面包屑 + 巨型大写标题 + 页签 | 路由层级 + 页面标题 + 当前库/计划/任务 ID |
| 告警横幅（DEGRADED） | 失败任务 / 只读媒体库 / 源端点离线 |
| KPI 数字条 | 待审核、待确认计划、运行中任务、失败任务、媒体库总数（全部真实数据） |
| 左侧"服务矩阵"表 | 媒体库矩阵（状态、来源、文件数、待审核、可写性） |
| 右栏"事故 / 容量 / 维护" | 待处理队列 / 任务进度 / 最近活动 |
| 底部标签 + 日志表 | 活动记录 / 任务流水 |

### 6.2 色彩

从参考图取样（背景 `#020D15`、薄荷绿 `#6DDF9A`、琥珀 `#EFAD32`、警示红 `#E85840`、浅薄荷正文 `#CDEAD5`、暗绿边框 `#1D4136`），与品牌琥珀 `#E2A24C` 合并：

**深色（默认，`ms-dark`）**

| 角色 | 值 | 用途 |
| --- | --- | --- |
| `--bg` | `#020D15` | 应用底色 |
| `--surface-1` | `#04121A` | 面板、表格底 |
| `--surface-2` | `#071B24` | 抽屉、弹层、输入框 |
| `--surface-3` | `#0A222C` | 悬停、选中行 |
| `--line` | `#14312F` | 1px 分隔线、网格 |
| `--line-strong` | `#1D4136` | 面板边框、控件边框 |
| `--text` | `#CDEAD5` | 正文（浅薄荷，不用纯白） |
| `--text-muted` | `#8C9E90` | 说明、元数据 |
| `--text-faint` | `#7C8F85` | 占位、禁用（取样值 `#61706B` 对比度不足，已提亮） |
| `--accent` | `#E2A24C` | 品牌主操作 |
| `--accent-hover` | `#F0B865` | 主操作悬停 |
| `--accent-ink` | `#1A1206` | 琥珀上的文字 |
| `--success` | `#6DDF9A` | 健康、可写、已完成 |
| `--info` | `#5FC9C0` | 链接、元数据源、进度 |
| `--warning` | `#EFAD32` | 低置信度、部分成功、只读 |
| `--danger` | `#E85840` | 失败、删除、撤销 |
| `--focus` | `#F2C879` | 焦点环 |
| `--grid` | `#0C2A2A` | 背景网格纹理 |

**浅色（`ms-light`，"日光控制台"）**

| 角色 | 值 |
| --- | --- |
| `--bg` | `#E8EDE8` |
| `--surface-1` | `#F2F6F1` |
| `--surface-2` | `#FFFFFF` |
| `--surface-3` | `#DDE6DE` |
| `--line` | `#C2D0C6` |
| `--line-strong` | `#9FB2A5` |
| `--text` | `#0E1F1A` |
| `--text-muted` | `#4E6259` |
| `--text-faint` | `#55685E` |
| `--accent` | `#9C5B16` |
| `--accent-hover` | `#8A5318` |
| `--accent-ink` | `#FFF8EA` |
| `--success` | `#2A6E47` |
| `--info` | `#1F6F6A` |
| `--warning` | `#8A5A12` |
| `--danger` | `#A8432F` |
| `--focus` | `#8A5318` |
| `--grid` | `#CFDAD2` |

所有正文/状态色对 `--bg`、`--surface-1`、`--surface-2`、`--surface-3` 的组合已按 WCAG AA（4.5:1）复核。深色 `--text-faint` 由取样值提亮为 `#7C8F85`，浅色 `--text-faint` 调为 `#55685E`，浅色 `--success` 调为 `#2A6E47`，其余保持。浅色主题下网格纹理透明度减半。

**主题默认**：深色是设计与截图评审的主目标；首次运行的偏好仍为 `system`，按系统偏好解析，不改变现有行为。

### 6.3 字体与排版

- 显示/标题：Archivo Variable，600–700，全大写，字距 `0.02–0.06em`；页面主标题 32–40px，面板标题 13–14px 大写。
- 正文：IBM Plex Sans Variable，基础 14px，密集表格 13px。
- 数据：IBM Plex Mono，路径、ID、计数、时间戳；数字使用 `tabular-nums`。
- 不新增字体依赖。

### 6.4 形状、边框与效果

- 圆角统一 2px；不使用柔和投影；层级用 `1px` 边框与表面明度表达。
- 面板结构：细边框容器 + 大写标题栏 + 可选右上角操作/状态。
- 背景：低透明度网格线（`repeating-linear-gradient`），随主题切换强度。
- 状态用文字徽标 + 小色点，不依赖颜色单独传达信息。
- 焦点环 2px，偏移 2px。

### 6.5 布局与断点

- 外壳：56px 顶部通栏；其下 32px 面包屑行；内容最大宽度 1600px，左右 24px。
- 仪表盘桌面：告警条 → 5 格 KPI → 左主（2fr）/右辅（1fr）→ 底部标签与日志。
- 断点：≥1280 三栏/完整构图；960–1279 两栏；640–959 单栏 + 折叠右栏；<640 单栏 + 底部工作栏 + 抽屉导航。
- 页面按任务重组，不强制每页复制 KPI 条。

### 6.6 动效

- 只在仪表盘首屏与审核接触印相各做一次编排式入场（淡入 + 轻微上移）。
- 尊重 `prefers-reduced-motion`；不使用循环辉光或闪烁。

## 7. 外壳设计

- **顶部通栏**：左起 spider 标志 + 产品名；系统状态胶囊（任务运行/失败/正常）；中部搜索入口（打开 `⌘K` 命令面板）；右侧版本徽标、设置图标、主操作按钮（扫描）。写入能力不在顶栏全局展示，仍由媒体库页面按库显示。
- **顶栏扫描**：0 个媒体库时导航到新建向导；1 个时直接打开现有 `ScanDialog`；多个时先弹出媒体库选择器。不提供"扫描全部"这类后端不存在的行为。
- **导航**（2026-12-02 更新，见 [顶部导航重排](./2026-12-02-top-nav-reorg-design.md)）：一级入口 5 个（工作台、审核、计划、任务、媒体库），媒体源端点固定在右侧操作区，移除「资产」下拉；审核/计划/任务保留现有计数徽标。
- **面包屑**：由路由 meta 生成，末级显示当前实体 ID/名称。
- **移动端**：抽屉承载全部入口；保留现有底部工作栏、命令面板、快捷键对话框、活动胶囊、Toast。
- **移除**：`SidebarNav`、侧栏折叠状态与相关 store 字段；`app-shell.spec.ts` 中侧栏断言随外壳重写（已批准）。
- 键盘顺序：跳过链接 → 品牌 → 全局导航 → 搜索 → 页面主操作 → 主内容。

## 8. 逐页设计

> **2026-11-30 更新**：审核工作台与计划详情的布局已由 [`2026-11-30-console-completion-design.md`](./2026-11-30-console-completion-design.md) 取代（KPI + 主面板 + 右栏 + 操作区）；其余页面仍按本表。

| 页面 | 构图 |
| --- | --- |
| 仪表盘 | 严格复刻参考图：告警条、5 格 KPI（待审核、待确认计划、运行中任务、失败任务、媒体库总数）、媒体库矩阵、右栏待处理队列/运行任务环/最近计划、底部「任务流水 / 失败任务」标签（均为真实列表，不做假日志） |
| 登录 / 初始化 | 居中控制面板卡片，网格背景，顶部品牌标志；错误用 `alert-error` |
| 媒体库列表 | 标题 + 统计条 + 媒体库矩阵表（由现有卡片网格改为表格，仅表现变化）；不加筛选、搜索、视图切换或新 URL 状态；保留查看、扫描、删除等现有操作 |
| 媒体库详情 | 标题/面包屑 + 现有六个页签（概览、剧集、排除项、模板、计划、危险区）+ 既有表格与抽屉；保留 `?tab=` 契约 |
| 媒体库向导 | `steps` 步骤条 + 单列表单面板 |
| 媒体源 | 表格 + 侧滑表单 + 预检对话框 |
| 审核工作台 | 三栏：队列 / 接触印相 / 详情；选中状态用琥珀左边线；保持键盘与批量选择行为 |
| 计划列表 | 标题 + 统计条 + 账本表 + 筛选 |
| 计划详情 | 摘要条 + 账本 + 底部固定操作栏（确认/撤销，危险动作非默认焦点）+ 任务条 |
| 任务中心 | 表格 + 进度环 + 任务抽屉 + 筛选 |
| 设置 | 页内锚点导航（不是侧栏）+ 分区面板 + 保存条 |
| 开发令牌 / 不可用页 | 简单面板与表格，沿用同一视觉 |

**仪表盘数据口径**：KPI 第五格为媒体库总数。媒体库矩阵列为名称、媒体类型、来源、单集数（`stats.episodes`）、待审核（`stats.review_pending`）、可写性（`effective_writable`）；"状态"由可写性与待审核数派生，不新增后端字段，也不把单集数标成"文件数"。右栏与底栏只消费现有 `listTasks`、`listPlanSummaries`、`listLibraries` 返回；不展示没有历史来源的"活动日志"。与领域术语"操作记录"（已执行的文件操作）区分开，不混用。

## 9. 组件映射

保留 `src/components/base/*` 的 props、variants、`data-testid`，只替换内部实现；页面不直接散落 daisyUI 类。

| 现有组件 | daisyUI / Tailwind |
| --- | --- |
| AppButton | `btn` + `btn-primary` / `btn-error` / `btn-ghost`；loading 用 `loading loading-spinner` |
| AppInput / Field | `input`、`fieldset`、`label` |
| Banner | `alert` + `alert-warning/error/info/success` |
| StatusBadge / ReadOnlyBadge / CapabilityChips | `badge` + `badge-outline`；状态点 `status` |
| SegmentedControl / LibraryTabs | `join` + `btn` / `tabs tabs-border` |
| ConfirmDialog / Drawer | Reka UI 行为 + `modal` / `modal-box` / `modal-action` |
| ToastHost | `toast` + `alert` |
| EmptyState / ErrorState | 细边框面板 + `status` 图标 |
| FileTable / SeriesTable | `table table-sm`，表头大写、细边框按参考图定制 |
| PlanLedger | 保留账本语义结构，表头/行用工具类 |
| TaskProgress | `progress` + `radial-progress` |
| 仪表盘 KPI 条 | `stats` + `stat` |
| 顶栏 / 导航 / 更多菜单 | `navbar`、`menu menu-horizontal`、`dropdown` |
| 面包屑 | `breadcrumbs` |
| 向导步骤 | `steps` |
| 快捷键 | `kbd` |

新增内部构件（不新增公共 API）：`Panel`、`PanelHeader`、`StatStrip`、`AlertBanner`。实施前逐个阅读 daisyUI 组件指南，按指南修正结构。

## 10. 主题与令牌工程

- 新建 `src/styles/app.css` 作为样式入口，按顺序：Tailwind 引入 → daisyUI 插件与主题 → `@theme` 映射 → 旧变量别名 → base 层。
- daisyUI 自定义主题名 `ms-dark`、`ms-light`；`<html data-theme="ms-dark|ms-light">`，`data-density` 继续控制行高。
- `@theme` 映射颜色、字体、字号、间距；daisyUI 主题变量（`--color-base-100/200/300`、`--color-base-content`、`--color-primary`、`--color-secondary`、`--color-accent`、`--color-neutral`、`--color-info`、`--color-success`、`--color-warning`、`--color-error`）取自 6.2。
- 旧变量别名：`--bg: var(--color-base-100)`、`--surface-1: var(--color-base-200)`、`--surface-2: var(--color-base-300)`、`--line: ...` 等，保证未迁移页面不变。
- S0 同时把 `tests/unit/tokens.spec.ts` 的解析目标从 `tokens.css` 改为 `app.css` 的 `ms-dark` / `ms-light` 主题块，继续校验 6.2 的对比度组合（新增 surface-3）。
- 迁移完成后删除 `tokens.css` 历史变量与别名；`base.css` 只保留确实需要全局声明的规则（跳过链接、焦点环、`sr-only`、reduced-motion）。

## 11. 迁移切片

每片完成的定义：`pnpm typecheck && pnpm lint && pnpm test && pnpm e2e && pnpm check:bundle` 全绿；该片页面的 axe 扫描通过；相关视觉快照更新；行为不变。

| 切片 | 内容 | 出口 |
| --- | --- | --- |
| S0 | Tailwind 4 + daisyUI 5 接入、主题、顶栏外壳、base 组件、令牌别名 | 外壳与基础组件可运行；旧页面仍可打开 |
| S1 | 登录 / 初始化 | 最小表单闭环，视觉达标 |
| S2 | 仪表盘 | 严格复刻参考图；新增仪表盘快照 |
| S3 | 媒体库列表/详情/向导 + 媒体源 | 主数据路径迁移完成 |
| S4 | 审核工作台 | 三栏与接触印相迁移；审核快照更新 |
| S5 | 计划列表/详情 | 账本、确认、撤销迁移；计划快照更新 |
| S6 | 任务中心 + 设置 + 开发令牌 + 不可用页 | 全站迁移完成，清理旧样式 |

## 12. 测试、验收与文档

**行为契约**：除已批准的外壳导航变化外，交互行为、路由、API 调用、URL 状态、键盘操作、i18n 文案保持不变。测试只允许因 DOM/class 变化做等价调整，不允许放宽断言。

**验收清单**

1. 116 个 unit/component 测试全绿（含迁移后的 token 对比度测试）；`typecheck`、`lint`、`format:check` 通过。
2. e2e 全绿；axe serious/critical 为 0。
3. 视觉快照：更新 login / review / plan-ledger，新增 dashboard / libraries / settings。
4. 首屏 JS gzip ≤ 250KB；审核页与计划详情各 ≤ 80KB。
5. 在 1440 / 1024 / 390 三个宽度人工核对每页：无横向溢出、焦点可见、深浅主题都可用。
6. 全站搜索旧 CSS 类与 `tokens.css` 变量，确认清理完成（少数经说明的例外保留）。

**文档**

- 新建 ADR 0012，记录采用 Tailwind 4 + daisyUI 5、自定义主题、保留 Reka UI，并取代 `frontend-design.md` §0.1-2、§4、§6 样式行、§13 D1。
- `frontend-design.md` 顶部加状态说明："视觉方向已被 ADR 0012 与本设计取代；信息架构、接口与验收部分继续有效。"
- `GLOSSARY.md` 不新增领域术语；视觉词汇（控制台、面板、KPI 条）不属于领域模型。

## 13. 风险与缓解

| 风险 | 缓解 |
| --- | --- |
| 失去品牌辨识度，变成通用后台 | 自定义主题 + 参考图对照 + 每片截图评审 |
| daisyUI 默认皮肤渗入 | 主题集中定义，组件封装，review 时检查圆角/投影/间距 |
| 短期新旧样式冲突 | 令牌别名 + 每片只动一个域 + `@layer` 顺序固定 |
| 体积超预算 | daisyUI 只产 CSS；不引入其 JS；每片跑 `check:bundle` |
| 测试因 class 变化破碎 | 保留 258 个 `data-testid`；少量 class 断言随实现更新 |
| a11y 回退 | Reka UI 保留；每片 axe 扫描 |
| Tailwind 4 / Vite 8 兼容问题 | S0 第一件事验证 dev + build + 主题切换 |

## 14. 留给实现者的决定

- 逐个阅读 daisyUI 组件指南后确定精确 DOM 结构（尤其 `modal`、`drawer`、`stats`、`table`）。
- 网格纹理的透明度与线宽。
- 各页面标题层级、面板内边距与 KPI 数字字号的具体取值（在 6.3/6.5 范围内）。
- 哪些复杂定制（接触印相、账本网格、动效）保留 scoped CSS。
- 视觉快照的像素容差。
- 旧 `--font-*`、字号变量如何映射到 Tailwind `@theme` 的命名。

## 15. Builder 审查后由作者确定的事项

独立 builder 审查提出的 8 个问题，均已核实并作出决定：

1. **对比度不达标**（事实成立）：修正为深色 `--text-faint #7C8F85`、浅色 `--text-faint #55685E`、浅色 `--success #2A6E47`；token 测试随 S0 迁到 `app.css` 主题块，并新增 surface-3 组合。
2. **第五个 KPI**：媒体库总数；媒体源数量不占 KPI 格。
3. **矩阵与活动面板数据**：只映射现有字段（见 §8 数据口径）；单集数不称"文件数"；不做无来源的活动日志。
4. **媒体库详情页签**：保留现有六个页签与 `?tab=` 契约，不合并为三个。
5. **媒体库列表**：只把卡片网格改为矩阵表，不加筛选、搜索、视图切换或新 URL 状态。
6. **顶栏写入模式**：移除全局徽标，只保留版本；可写性继续在媒体库页面按库展示。
7. **顶栏扫描**：按媒体库数量选择直达、选择器或新建向导，不提供"扫描全部"。
8. **默认主题**：深色只是设计与评审主目标；首次运行仍按 `system` 解析，不强制深色。

## 16. 交付范围与剩余工作（2026-11-30 执行结果）

> **收尾完成（2026-11-30）**：本节列出的剩余迁移已全部完成。56 个 scoped `<style>` 已删除，`app.css` 的 legacy 别名块已移除，`base.css` 改用新 token；仅保留 `app.css` 中的 `review-queue__reveal` 关键帧与 `base.css` 的密度规则两处书面例外。

**已交付**

- Tailwind CSS 4 + daisyUI 5 主题与 token 桥；`ms-dark` / `ms-light`；`tokens.css` 已删除，旧变量以别名保留在 `app.css`。
- 顶部通栏外壳、面包屑、全局扫描动作、移动与平板导航（底部工作栏到 `<lg`）。
- 基础组件：AppButton、AppInput、Field、Banner、StatusBadge、CapabilityChips、EmptyState、ErrorState、ToastHost、Drawer、ConfirmDialog、SegmentedControl、AppPanel、StatStrip、AlertBanner。
- 仪表盘 KPI/矩阵/右栏/任务流水；媒体库列表矩阵、详情页签、向导步骤；媒体源矩阵、表单抽屉、预检；设置页锚点导航与表单。
- 深色为主、浅色可用；首屏主题内联脚本；Playwright 深色截图（dashboard/libraries/settings/review/plan-ledger/login）与 axe 扫描。

**仍待迁移（下一次迭代）**

- 审核工作台与接触印相：`ReviewPage.vue`、`ReviewQueue.vue`、`SeasonBlock.vue`、`CandidatePanel.vue`、`ConfidenceMeter.vue`、`PosterFrame.vue`、`SeriesDetailPanel.vue` 等仍以 scoped CSS 为主。
- 计划详情与操作栏：`PlanDetailPage.vue`、`PlanActionBar.vue`、`ConfirmArm.vue`、`LedgerRow.vue`、`PlanTaskStrip.vue`、`SeriesSidecars.vue`、`SidecarChips.vue` 等。
- 其余仍带 scoped `<style>` 的组件（约 36 个）；迁移时同步删除对应样式块。
- `app.css` 中保留的 legacy 别名块（约 70 行）在确认无引用后删除。
- 已迁移页面的死样式：`DashboardPage.vue` 的 shelf 样式、`LibrariesPage.vue` 的 card 样式、`TaskProgress.vue` 的 track/bar 样式。
- 首屏浅色预览截图、PWA `theme-color` 随主题切换、面包屑实体名称、移动端品牌可访问名的持续 axe 覆盖。
