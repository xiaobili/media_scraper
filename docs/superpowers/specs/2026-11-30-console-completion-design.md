# 控制台收尾设计：审核工作台、计划详情与剩余组件迁移

| 项 | 内容 |
| --- | --- |
| 日期 | 2026-11-30 |
| 状态 | 已实现（2026-11-30） |
| 关系 | 延续 `2026-11-30-retro-futurist-redesign-design.md`；取代其 §8 中审核工作台与计划详情的布局描述 |
| 术语 | [`GLOSSARY.md`](../../../GLOSSARY.md) |
| 视觉参考 | <https://img.daisyui.com/images/blueprint/lg/front-end-skill.png> |

## 1. 意图

上一阶段交付了外壳、主题、基础组件与部分页面；审核工作台、计划详情和 56 个仍带 scoped CSS 的组件仍是旧布局，只换了新配色。本阶段把它们完成到参考图的控制台构图，并清掉剩余的 scoped CSS 与 legacy 变量。

**核心变化**：审核工作台与计划详情不再保留旧的三栏/纯账本构图，改为参考图的"KPI 条 + 主面板 + 右栏 + 底部/固定操作区"。

## 2. 目标、非目标、反目标

**目标**

1. 审核工作台：KPI 条 + 队列表格（海报缩略图）+ 右栏详情（候选/文件标签页）+ 批量条。
2. 计划详情：摘要 KPI 条 + 账本主面板 + 右栏摘要/任务/侧车 + 固定操作栏。
3. 全部 56 个 scoped `<style>` 迁移到 Tailwind/daisyUI；删除 `app.css` 的 legacy 别名块。
4. 行为、路由、URL 状态、i18n、`data-testid` 与测试钩子不变。
5. 每片可发布，截图、axe、单测、预算全绿。

**非目标**

- 不新增功能、不改后端/API/领域逻辑。
- 不改变审核的批量、锁定、刮削、撤销语义。
- 不重做登录、仪表盘、媒体库/媒体源、设置页的既有构图（只清理死样式）。

**反目标**

- 为了参考图而丢掉"逐条判断"的焦点（大海报、候选对比、文件列表必须仍在首屏可达）。
- 新旧视觉长期并存，或只换了颜色却宣称完成。
- 删掉测试/放宽断言来通过迁移。

## 3. 约束

- Tailwind 4 + daisyUI 5 主题 `ms-dark` / `ms-light` 不变；不新增 UI 库。
- 圆角统一 2px；不使用柔和投影；不使用 `dark:` 变体。
- 保留 258 个 `data-testid` 与测试钩子 `.review__grid`（如仍需要）、`.data-table--cards`、`.relative-time`、`.toast-host`。
- 保留 Reka UI 的浮层行为。
- 首屏 JS ≤250KB；审核页/计划详情 ≤80KB。
- 深色是截图评审主目标；首屏主题脚本已存在。

## 4. 现状

- 56 个 `.vue` 文件带 scoped `<style>`，非空 CSS 约 3,289 行；56 个仍引用 legacy 变量。
- 审核簇 11 个文件/824 行（SeriesTable 133、SeriesDetailPanel 113、CandidatePanel 107、ReviewQueue 83、ReviewSelectionStrip 81、SeasonBlock 75、SeriesRow 73 等）。
- 计划簇 9 个文件/336 行（PlanLedger 72、LedgerRow 70、SeriesSidecars 73）。
- 页面 hosts 12 个/1,109 行（ReviewPage 113、LibraryDetailPage 133 等）。
- 仅 3 处仍是 4px：ActivityPill、LibrariesPage、SourcesPage；统一改 2px。
- 审核页直接依赖 11 个子组件；计划详情直接依赖 11 个。

## 5. 方案与取舍

| 方案 | 取舍 | 结论 |
| --- | --- | --- |
| A. 保留旧三栏/纯账本，只换色 | 风险最低，但没有完成用户要的参考图布局 | 否决 |
| B. 参考图构图：KPI + 主面板 + 右栏 + 操作区 | 与参考图一致；审核聚焦仍在右栏 | **选定** |
| C. 全部改成通用仪表盘表格 | 最像参考图，但丢掉大海报/候选/文件的判断焦点 | 否决 |

## 6. 布局设计

### 6.1 审核工作台

```
资产 / 媒体库 / 审核 · E2E 剧集库
审核工作台                                   [库详情] [刷新]
┌ 待审核 12 ┬ 低置信度 6 ┬ 已匹配 2 ┬ 已锁定 1 ┬ 未识别 0 ┐
┌ 队列（2fr）──────────────────────────────┬ 详情（1fr）──────────────┐
│ [搜索] [状态筛选]                         │ [大海报] 剧名 · 年份     │
│ ☐ [缩略图] Show            0.62 低置信度 │ 匹配状态 · 置信度        │
│ ☐ [缩略图] Second Show     0.91 已匹配   │ 候选人列表 / 锁定 / 刮削 │
│ ...                                      │ [季集] [文件] 标签页     │
└───────────────────────────────────────────┴──────────────────────────┘
[批量条：已选 2 · 开始刮削 · 生成计划]
```

- KPI 数据来自现有 `counts`（五个状态），不新增接口。
- 队列表格复用 `SeriesRow` 的选中/多选/键盘行为；海报缩略图来自 `PosterFrame`。
- 右栏顶部是海报（上限约 200px 高）与状态；其下 `CandidatePanel` **始终可见**（候选比较不藏在标签页后）；再下是 `[季集] [文件]` 标签页，承载 `SeasonBlock` 与 `FileTable`。`detail-tab-seasons` / `detail-tab-files` 保留。
- 批量条复用 `ReviewSelectionStrip`，固定在队列表格上方或底部。
- 移动端：右栏变抽屉/底部面板，保留 `review-mobile-back`、`review-detail`；筛选/搜索/URL 状态不变。

### 6.2 计划详情

```
工作 / 执行计划 / #42
执行计划 #42                                  [状态徽标]
┌ 条目 128 ┬ 重命名 1 ┬ 归档 2 ┬ 失败 0 ┬ 已完成 128 ┐
┌ 账本（2fr）──────────────────────────────┬ 摘要（1fr）──────────────┐
│ [状态] [动作] [剧集]                       │ 计划信息 / 媒体库 / 时间  │
│ 执行前 → 执行后 / 状态 / 侧车产物          │ 任务进度 / 侧车产物      │
└───────────────────────────────────────────┴──────────────────────────┘
[固定操作栏：确认 · 执行 · 重试失败 · 撤销]
```

- KPI 来自 `plan.summary`（条目/重命名/归档/失败/已完成），失败与已完成按现有条目状态派生；没有的字段不展示。
- 顶部 KPI 条复用 `PlanSummaryBar` 的计数（条目/重命名/归档/失败/已完成），`plan-summary` testid 保留。
- 页头保留：返回、撤销链链接（`plan-original-link`）、只读横幅、操作错误、结果行（`plan-result`）、状态徽标；这些是页面级状态，不搬进右栏。
- 右栏承载：计划信息（媒体库、模式、创建/确认/执行时间）、任务进度（`PlanTaskStrip`）、侧车产物（`SeriesSidecars` / `SidecarChips`）。
- 账本复用 `PlanLedger` / `LedgerRow`；固定操作栏复用 `PlanActionBar` / `ConfirmArm`，危险动作非默认焦点。

### 6.3 计划 KPI 口径

- `apply` 计划：条目、重命名、归档、失败、已完成（`succeeded`）；`skipped` 不计入已完成，在条目格旁以 `跳过 N` 小字提示。
- `undo` 计划：条目、已撤销（`undone`）、失败、跳过、待处理（`pending`）。
- 全部数字来自现有 `plan.summary` 与条目状态，派生函数放在 `lib/plan.ts`，不新增接口。

### 6.4 操作栏与移动端

- `lg+`：操作栏 `sticky bottom-0`，账本在其上方滚动。
- `<lg`：操作栏贴在底部工作栏之上（`bottom: calc(3.5rem + env(safe-area-inset-bottom))`），单行紧凑；`ConfirmArm` 在栏内展开，最高约 40vh，内部可滚动，不覆盖整个账本。
- 移动端右栏（计划/审核）堆叠到主面板下方或改为抽屉；审核保留 `review-mobile-back`。

### 6.5 审核队列的表格语义

- 队列使用真正的 `<table>`（与 `SeriesTable` 一致），行是 `<tr tabindex="0">`，勾选框在单元格内；`series-row-{id}` 放在 `<tr>`，`series-select-{id}` 保留在 checkbox。
- `SeriesRow` 改为渲染 `<tr>`（或拆出 `SeriesQueueRow`），保留选中/多选/键盘行为；`.data-table--cards` 的移动端列转卡片行为保留。
- 不把 `SeriesRow` 的 `<li><button>` 直接塞进表格（无效 HTML）。

## 7. 组件与 CSS 迁移

### 7.1 切片顺序

1. **审核工作台**：ReviewPage + ReviewQueue + SeriesRow + SeriesDetailPanel + CandidatePanel/Card + FileTable + SeasonBlock + ConfidenceMeter + PosterFrame + ReviewSelectionStrip + ReviewStateFilter + ReviewEntryPage。
2. **计划详情**：PlanDetailPage + PlanLedger + LedgerRow + PlanActionBar + ConfirmArm + PlanTaskStrip + SeriesSidecars + SidecarChips + PlanSummaryBar + PlanCreateDialog + TaskProgress + TaskDrawer + PlansPage。
3. **设置**：AccountSettings、AppearanceSettings、CacheSettings、ProviderSettingsForm、ProxySettingsForm、SecretField、SettingsSection、SystemSettings、SettingsPage。
4. **任务**：TasksPage、TaskDrawer、TaskProgress、ActivityPill。
5. **外壳浮层**：CommandPalette、ShortcutsDialog、AppShell 的 skip link。
6. **媒体库编辑/抽屉**：TemplateEditor、LibrarySettingsDrawer、ChipListEditor、ExclusionsEditor、ScanDialog、DangerZone、SeriesTable、LibraryDetailPage、LibraryWizardPage。
7. **媒体源与基础叶子**：SourceFormDrawer、PreflightDialog、SourcesPage、PathText、SourceStatus。
8. **收尾**：删除 DashboardPage/LibrariesPage/TaskProgress 的死样式、`app.css` legacy 别名块、未使用的 `--radius-2`；迁移 `DevTokensPage`；把 `base.css` 的 legacy 变量改写为新 token/Tailwind（保持现有外观）；全量验证。

每片：先写/改失败测试 → 实现 → 全量单测 → 该片 e2e/截图 → 提交。

### 7.2 书面例外

书面例外（最终，仅此两处）：`app.css` 的 `.review-queue__reveal tr` 关键帧（审核队列显影）；`base.css` 的 `[data-density="compact"|"comfortable"] table th/td` 行密度规则。除此之外无 scoped `<style>`，也无 legacy `var(--bg|--surface|--text|...)` 变量。

## 8. 行为与测试契约

- 交互、路由、URL 状态、i18n、`data-testid`、键盘操作、批量/锁定/刮削/撤销行为不变。
- 测试只做 DOM/类名变化的等价调整；不放宽断言。
- e2e 按文件独立运行（既有约束）；`assets.spec.ts` 覆盖审核/计划截图，`review-state-filter.spec.ts` 覆盖移动布局。
- 新增/更新截图：审核工作台、计划详情；如有布局变化，同时更新登录/仪表盘/媒体库/设置。
- axe serious/critical 为 0；390/768 无横向溢出。

## 9. 验收

1. 56 个 scoped `<style>` 全部删除（例外清单除外）；`grep -rn "<style" src` 只剩允许的例外。
2. `grep -rn "var(--bg\|--surface\|--text\|--line\|--accent\|--danger\|--radius-2" src` 无结果；legacy 别名块删除。
3. 全量单测、typecheck、lint、format、build、bundle 通过。
4. 两个 e2e 文件独立运行通过；截图更新且差异符合预期。
5. 1440 / 1024 / 390 人工核对：无横向溢出、焦点可见、危险动作非默认焦点、右栏在窄屏正确降级。

## 10. 风险

| 风险 | 缓解 |
| --- | --- |
| 审核页改为表格后丢失"逐条判断"焦点 | 大海报与候选对比固定在右栏；每片截图评审 |
| 计划账本表格化后失去前后对比 | 保留 `LedgerRow` 的前后路径与 `.data-table--cards` |
| 56 个文件一次性改动的回归面 | 按簇切片，每片全量测试 + 截图 |
| 删除 scoped CSS 导致旧变量悬空 | 每片 grep legacy 变量；最后统一删除别名块 |
| 右栏在移动端遮挡操作 | 抽屉/底部面板，保留返回按钮与固定操作栏 |

## 11. 留给实现者

- 队列表格的列宽、缩略图尺寸、右栏 `[季集] [文件]` 的默认页。
- 计划右栏三块（计划信息/任务/侧车）的堆叠顺序与操作栏精确高度。
- 例外清单的具体规则。
- 截图容差与移动断点的具体像素。
