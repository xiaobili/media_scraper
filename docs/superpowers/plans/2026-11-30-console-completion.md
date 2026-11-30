# 控制台收尾实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把审核工作台、计划详情改成参考图的控制台构图，并清掉剩余 56 个组件的 scoped CSS 与 legacy 变量。

**Architecture:** 审核页 = KPI 条 + 队列语义表格 + 右栏详情（海报/候选常驻/季集与文件标签）+ 批量条；计划详情 = 摘要 KPI + 账本主面板 + 右栏摘要/任务/侧车 + 固定操作栏。其余组件按 8 个切片删除 scoped `<style>`，用 Tailwind/daisyUI 工具类重写；每片保持行为、`data-testid`、测试钩子与截图可验证。

**Tech Stack:** Vue 3.5 + TypeScript + Vite 8、Tailwind CSS 4、daisyUI 5、Reka UI、Vitest、Playwright、axe。

**Spec:** `docs/superpowers/specs/2026-11-30-console-completion-design.md`

> **执行结果（2026-11-30）**：17 个任务全部完成。56 个 scoped CSS 已迁移，`app.css` legacy 别名块与 `tokens.css` 已删除，`base.css` 改用新 token；全量单测/typecheck/lint/format/build/bundle 与两个 e2e 文件通过，`dashboard/libraries/settings/review/plan-ledger` 截图已更新。

## Global Constraints

- Tailwind 4 CSS-first；daisyUI 5；主题 `ms-dark` / `ms-light`；不使用 `dark:` 变体。
- 圆角统一 2px（`rounded-xs`）；不使用柔和投影；modal-box 必须 `shadow-none`。
- 行为、路由、URL 状态、i18n、258 个 `data-testid` 不变；测试只做 DOM/类名变化的等价调整。
- 保留测试钩子：`.data-table--cards`、`.review__grid`、`.review-state-filter`、`.relative-time`、`.toast-host`。
- 保留 Reka UI 的浮层行为与焦点管理。
- 首屏 JS gzip ≤250KB；审核页与计划详情 chunk ≤80KB。
- e2e 按文件独立运行（`assets.spec.ts` 与 `review-state-filter.spec.ts` 分开调用，各自重建数据库）。
- 深色是截图评审主目标；截图视口 1440×900；390/768 不得横向溢出；axe serious/critical 为 0。
- 不新增功能、不改后端/API；KPI 只用现有真实数据。

## Review Focus

1. **候选被标签页藏起来**：宽屏选中剧集后，`candidate-query` 不点标签页就应可见；Task 4 的 review-page 测试固定。
2. **计划操作栏与移动底栏重叠**：390/768 下操作栏必须贴在底部工作栏之上，不遮住账本；Task 6 与 Task 17 的 e2e 固定。
3. **undo/skipped 的 KPI 口径**：undo 计划显示"已撤销"，skipped 不计入"已完成"；Task 1 的单测固定。
4. **审核队列的表格可访问性**：行是 `<tr tabindex="0">`，checkbox 有可访问名，键盘选择仍工作；Task 2 固定。
5. **legacy 变量残留**：迁移文件不得再出现非 `--ms-*` / `--color-*` 的 `var()`；Task 2 建立的 inventory 测试逐片扩充，Task 17 全量收口。

## File Map

**新建**

- `frontend/tests/unit/migration-inventory.spec.ts` — 迁移文件清单与"无 scoped style / 无 legacy 变量"断言
- `frontend/tests/unit/plan-kpi.spec.ts` — `planKpi` 派生测试

**主要修改**

- 审核：`src/pages/ReviewPage.vue`、`ReviewEntryPage.vue`；`src/components/media/{ReviewQueue,SeriesRow,SeriesDetailPanel,CandidatePanel,CandidateCard,FileTable,SeasonBlock,ConfidenceMeter,PosterFrame,ReviewSelectionStrip,ReviewStateFilter}.vue`
- 计划：`src/pages/{PlanDetailPage,PlansPage}.vue`；`src/components/plans/{PlanLedger,LedgerRow,PlanActionBar,ConfirmArm,PlanTaskStrip,SeriesSidecars,SidecarChips,PlanSummaryBar,PlanCreateDialog}.vue`；`src/lib/plan.ts`
- 其余簇：`src/components/settings/*`、`src/components/tasks/*`、`src/components/shell/{CommandPalette,ShortcutsDialog,ActivityPill}.vue`、`src/components/libraries/*`、`src/components/sources/*`、`src/components/base/{PathText,SourceStatus}.vue`、`src/pages/{TasksPage,SettingsPage,SourcesPage,LibraryDetailPage,LibraryWizardPage,DevTokensPage}.vue`
- 收尾：`src/styles/app.css`（删除 legacy 别名块）、`src/styles/base.css`（改为新 token/工具类）、`docs/superpowers/specs/2026-11-30-console-completion-design.md`（例外清单）

## Conversion Recipe（每个组件簇任务共用）

1. 读组件现有 `<style scoped>` 与模板；记录**语义钩子类**（`.data-table--cards`、`.review__grid`、`.review-state-filter`、`.relative-time`、`.toast-host`、`.source-status`、`.mobile-tab-bar`、`.batch-strip__item` 等）——这些类名保留在元素上，只删样式块。
2. 颜色：`--text`→`text-base-content`、`--text-muted`→`text-muted`、`--text-faint`→`text-faint`、`--line`→`border-line`、`--line-strong`→`border-line-strong`、`--surface-1/2/3`→`bg-base-200/300`/`bg-surface-3`、`--accent`→`primary`、`--danger`→`error`、`--success/--warning/--info`→`success/warning/info`。
3. 间距：`--space-1/2/3/4/5/6/7/8` → `1/2/3/4/6/8/12/16`；字号：`--text-2xs/xs/sm/base/lg/xl/2xl` → `text-2xs/xs/sm/base/lg/xl/2xl`；字体：`font-display` / `font-sans` / `font-mono`。
4. 圆角 2px → `rounded-xs`；4px → `rounded-xs`；删 `box-shadow`；边框 → `border border-line` / `border-line-strong`。
5. `display:grid/flex` → `grid`/`flex` + `gap-*`；响应式媒体查询 → `sm:` / `md:` / `lg:` / `max-sm:` 工具类。
6. 保留 `:deep()` 依赖的钩子类（如 `ChipListEditor` / `ExclusionsEditor` 的 `.app-input`）；必要时给子元素加稳定类。
7. 无法用工具类表达的动画/复杂选择器，移入 `app.css` 的 `@layer utilities` 并记录到 spec 的例外清单；否则删除整个 `<style>`。
8. 跑该组件现有的 component spec + inventory test；截图任务另跑 e2e。

---

### Task 1: 计划 KPI 派生函数

**Files:**
- Modify: `frontend/src/lib/plan.ts`
- Create: `frontend/tests/unit/plan-kpi.spec.ts`

**Interfaces:**
- Produces: `export interface PlanKpi { total: number; rename: number; archive: number; failed: number; completed: number; skipped: number; undone: number; pending: number }`
- Produces: `export function planKpi(plan: Pick<PlanDetail, "kind" | "summary" | "items">): PlanKpi`
- Consumes: `planItemCounts(items)`（已存在于 `lib/plan.ts`）

- [ ] **Step 1: 写失败测试**

```ts
const applyPlan = {
  kind: "apply",
  summary: { items: 128, rename: 1, archive: 2 },
  items: [
    ...Array.from({ length: 120 }, (_, i) => ({ id: i, action: "archive", status: "succeeded" })),
    ...Array.from({ length: 5 }, (_, i) => ({ id: 120 + i, action: "archive", status: "skipped" })),
    ...Array.from({ length: 3 }, (_, i) => ({ id: 125 + i, action: "rename", status: "failed" })),
  ],
} as never;
expect(planKpi(applyPlan)).toEqual({
  total: 128, rename: 1, archive: 2, failed: 3,
  completed: 120, skipped: 5, undone: 0, pending: 0,
});

const undoPlan = {
  kind: "undo",
  summary: { items: 4 },
  items: [
    { id: 1, action: "archive", status: "undone" },
    { id: 2, action: "archive", status: "undone" },
    { id: 3, action: "archive", status: "undone" },
    { id: 4, action: "archive", status: "pending" },
  ],
} as never;
expect(planKpi(undoPlan)).toMatchObject({ total: 4, completed: 0, undone: 3, pending: 1 });
```

- [ ] **Step 2: 跑测试确认失败**

Run: `pnpm test tests/unit/plan-kpi.spec.ts`
Expected: FAIL（`planKpi` 不存在）。

- [ ] **Step 3: 实现 `planKpi`**

用 `planItemCounts(plan.items)` 取状态计数；`total/rename/archive` 优先用 `plan.summary`，缺失时按 `items` 派生；`completed = counts.succeeded`、`failed/skipped/undone/pending` 直接取计数。

- [ ] **Step 4: 跑测试确认通过**

Run: `pnpm test tests/unit/plan-kpi.spec.ts && pnpm typecheck`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/lib/plan.ts frontend/tests/unit/plan-kpi.spec.ts
git commit -m "feat(frontend): add plan KPI derivation" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: 迁移清单测试 + 审核队列语义表格

**Files:**
- Create: `frontend/tests/unit/migration-inventory.spec.ts`
- Modify: `frontend/src/components/media/SeriesRow.vue`, `ReviewQueue.vue`
- Test: `frontend/tests/component/series-row.spec.ts`, `review-queue.spec.ts`, `migration-inventory.spec.ts`

**Interfaces:**
- 保留 `SeriesRow` props `series,index,selected,selectionChecked?,selectionDisabled?` 与 emits `select,toggleSelection`；根元素从 `<li>` 改为 `<tr>`，`series-row-{id}` 留在 `<tr>`，`series-select-{id}` 留在 checkbox。
- 保留 `ReviewQueue` props/emits/testids；队列容器使用 `<table class="data-table data-table--cards table table-sm">`。

- [ ] **Step 1: 写失败测试**

```ts
// migration-inventory.spec.ts
const MIGRATED = [
  "src/components/media/SeriesRow.vue",
  "src/components/media/ReviewQueue.vue",
] as const;
const LEGACY = /var\(--(?!(ms-|color-))[a-z0-9-]+\)/;
describe.each(MIGRATED)("%s", (file) => {
  const source = readFileSync(resolve(process.cwd(), file), "utf8");
  it("has no scoped style block", () => expect(source).not.toContain("<style"));
  it("has no legacy variables", () => expect(source).not.toMatch(LEGACY));
});
```

在 `series-row.spec.ts` 增加：`expect(wrapper.get("[data-testid='series-row-7']").element.tagName).toBe("TR")`；在 `review-queue.spec.ts` 增加：`expect(wrapper.get("table").classes()).toEqual(expect.arrayContaining(["table","table-sm"]))`。

- [ ] **Step 2: 跑测试确认失败**

Run: `pnpm test tests/unit/migration-inventory.spec.ts tests/component/series-row.spec.ts tests/component/review-queue.spec.ts`
Expected: FAIL（仍是 `<li>`/`<ul>` 且有 scoped style）。

- [ ] **Step 3: 实现**

- `SeriesRow` 根改为 `<tr tabindex="0" @click>`，列：checkbox、序号、海报缩略图（`PosterFrame`）、标题/路径、置信度/状态。给每列加 `:data-label` 以支持 `.data-table--cards` 移动端。
- `ReviewQueue` 队列改为 `<table>` + `<thead>`；筛选/搜索/分页保持不变。
- 删除两个文件的 `<style scoped>`，按 Conversion Recipe 重写。

- [ ] **Step 4: 跑测试确认通过**

Run: `pnpm test tests/unit/migration-inventory.spec.ts tests/component/series-row.spec.ts tests/component/review-queue.spec.ts && pnpm typecheck`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/media/SeriesRow.vue frontend/src/components/media/ReviewQueue.vue frontend/tests/unit/migration-inventory.spec.ts frontend/tests/component/series-row.spec.ts frontend/tests/component/review-queue.spec.ts
git commit -m "refactor(frontend): render review queue as console table" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: 审核页 KPI 条与两栏构图

**Files:**
- Modify: `frontend/src/pages/ReviewPage.vue`
- Test: `frontend/tests/component/review-page.spec.ts`, `migration-inventory.spec.ts`

**Interfaces:**
- Modify `StatStrip` props to `{ items: StatItem[]; testIdPrefix?: string }`（默认 `"kpi"`）；test id 变为 `${testIdPrefix}-${item.key}`。
- Produces: `[data-testid="review-kpi-<state>"]`（`REVIEW_STATES` 五个状态，值来自现有 `counts`）。
- 保留 `review-root`、`.review__grid`、`review-detail`、`review-mobile-back`、`review--detail-open`、批量条 testids。
- 布局：KPI 条 → `.review__grid`（队列 2fr / 右栏 1fr）；批量条在 grid 上方。

- [ ] **Step 1: 写失败测试**

```ts
it("renders the review KPI strip from real counts", async () => {
  const { wrapper } = await mountPage();
  expect(wrapper.get('[data-testid="review-kpi-unmatched"]').text()).toContain("12");
  expect(wrapper.findAll('[data-testid^="review-kpi-"]')).toHaveLength(5);
  expect(wrapper.find(".review__grid").exists()).toBe(true);
});
```

- [ ] **Step 2: 跑测试确认失败**

Run: `pnpm test tests/component/review-page.spec.ts`
Expected: FAIL（无 KPI testid）。

- [ ] **Step 3: 实现**

- 给 `StatStrip` 增加 `testIdPrefix` prop（默认 `"kpi"`），并更新 `stat-strip.spec.ts`；审核页传 `test-id-prefix="review-kpi"`。
- 用 `StatStrip` 渲染五格，`items` 来自 `counts` 与 `seriesStateLabelKey`；null 显示 `—`。
- 把现有 `review__header`、批量条、`review__grid` 按新构图排列；`review__grid` 用 `grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]`。
- 删除 `ReviewPage` 的 `<style scoped>`，把剩余规则改为工具类；保留 `.review__grid` 钩子。

- [ ] **Step 4: 跑测试确认通过**

Run: `pnpm test tests/component/review-page.spec.ts tests/unit/migration-inventory.spec.ts && pnpm typecheck`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): add review KPI strip and console layout" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: 审核右栏详情（候选常驻 + 季集/文件标签）

**Files:**
- Modify: `frontend/src/components/media/SeriesDetailPanel.vue`, `frontend/src/pages/ReviewPage.vue`
- Test: `frontend/tests/component/series-detail-panel.spec.ts`, `review-page.spec.ts`, `migration-inventory.spec.ts`

**Interfaces:**
- `SeriesDetailPanel` 新增 `#candidates` 插槽，渲染在 facts 之后、`[季集][文件]` 标签之前；props/emits/testids 不变。
- ReviewPage 在宽屏把 `CandidatePanel` 放进该插槽；窄屏继续用现有 candidate drawer 与 `open-candidates` 事件。

- [ ] **Step 1: 写失败测试**

```ts
it("keeps candidates visible without opening a tab", async () => {
  const { wrapper } = await mountPage("/libraries/3/review?...&series=2");
  expect(wrapper.find('[data-testid="candidate-query"]').exists()).toBe(true);
  expect(wrapper.find('[data-testid="detail-tab-seasons"]').exists()).toBe(true);
  expect(wrapper.find('[data-testid="detail-tab-files"]').exists()).toBe(true);
});
```

- [ ] **Step 2: 跑测试确认失败**

Run: `pnpm test tests/component/review-page.spec.ts tests/component/series-detail-panel.spec.ts`
Expected: FAIL（候选不在详情内，或缺少插槽）。

- [ ] **Step 3: 实现**

- `SeriesDetailPanel` 模板在 facts 后加 `<slot name="candidates" />`；添加一个插槽测试。
- ReviewPage 把 `CandidatePanel` 从独立 `<aside>` 移入 `SeriesDetailPanel` 的 `#candidates` 插槽（宽屏）；窄屏保留现有 candidate drawer。
- 删除两个组件的 `<style scoped>`，按 Recipe 重写；海报上限约 200px。

- [ ] **Step 4: 跑测试确认通过**

Run: `pnpm test tests/component/review-page.spec.ts tests/component/series-detail-panel.spec.ts tests/unit/migration-inventory.spec.ts && pnpm typecheck`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): move candidates into review detail rail" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: 审核叶子组件迁移

**Files:**
- Modify: `frontend/src/components/media/{CandidatePanel,CandidateCard,FileTable,SeasonBlock,ConfidenceMeter,PosterFrame,ReviewSelectionStrip,ReviewStateFilter}.vue`, `frontend/src/pages/ReviewEntryPage.vue`
- Test: 对应 component specs + `migration-inventory.spec.ts`

- [ ] **Step 1: 扩充失败测试**

把上述文件加入 `MIGRATED`；在 `candidate-panel.spec.ts` / `file-table.spec.ts` / `review-page.spec.ts` 保留现有断言，并各加一条代表性子类断言（如 `candidate-card` 含 `card`、`file-table` 的 table 含 `table table-sm`）。

- [ ] **Step 2: 跑测试确认失败**

Run: `pnpm test tests/unit/migration-inventory.spec.ts tests/component/candidate-panel.spec.ts tests/component/file-table.spec.ts tests/component/review-page.spec.ts`
Expected: FAIL（仍有 `<style>`/legacy 变量）。

- [ ] **Step 3: 实现**

逐文件按 Conversion Recipe 删除 `<style scoped>`、改用工具类；保留所有 props/emits/testids；接触印相的显影动效若无法用工具类表达，移入 `app.css` 并记录例外。

- [ ] **Step 4: 跑测试确认通过**

Run: `pnpm test tests/unit/migration-inventory.spec.ts tests/component/candidate-panel.spec.ts tests/component/file-table.spec.ts tests/component/review-page.spec.ts tests/component/series-detail-panel.spec.ts tests/component/season-block.spec.ts && pnpm typecheck`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate review leaf components" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: 计划详情构图（KPI + 账本 + 右栏 + 固定操作栏）

**Files:**
- Modify: `frontend/src/pages/PlanDetailPage.vue`, `frontend/src/components/plans/PlanSummaryBar.vue`, `PlanActionBar.vue`, `ConfirmArm.vue`
- Test: `frontend/tests/component/plan-detail-page.spec.ts`, `plan-summary-bar.spec.ts`, `plan-action-bar.spec.ts`, `confirm-arm.spec.ts`, `migration-inventory.spec.ts`

**Interfaces:**
- `PlanSummaryBar` 根保留 `data-testid="plan-summary"`，内部改为 `StatStrip`（`test-id-prefix="plan-kpi"`）；数字来自 `planKpi`。
- `PlanActionBar` 根增加 `sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] lg:bottom-0 z-30`；`ConfirmArm` 在栏内展开，最大高度约 40vh、内部滚动。
- 页头保留 `plan-back`、`plan-title`、`plan-status`、`plan-original-link`、只读 Banner、操作错误、`plan-result`。

- [ ] **Step 1: 写失败测试**

```ts
it("renders the plan KPI strip and sticky action bar", async () => {
  const { wrapper } = await mountPage("/plans/42");
  expect(wrapper.get('[data-testid="plan-summary"]').find(".stats").exists()).toBe(true);
  expect(wrapper.findAll('[data-testid^="plan-kpi-"]').length).toBeGreaterThanOrEqual(4);
  expect(wrapper.get(".plan-action-bar").classes()).toEqual(
    expect.arrayContaining(["sticky", "bottom-[calc(3.5rem+env(safe-area-inset-bottom))]", "lg:bottom-0"]),
  );
  expect(wrapper.get('[data-testid="plan-title"]').exists()).toBe(true);
});
```

- [ ] **Step 2: 跑测试确认失败**

Run: `pnpm test tests/component/plan-detail-page.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现**

- `PlanSummaryBar` 用 `planKpi(plan)` + `StatStrip` 渲染：apply = 条目/重命名/归档/失败/已完成；undo = 条目/已撤销/失败/跳过/待处理；skipped 在条目格旁小字。
- `PlanDetailPage` 模板改为：header（页面级状态）→ `PlanSummaryBar` → 网格（`PlanLedger` 2fr / 右栏 1fr 放计划信息、`PlanTaskStrip`、`SeriesSidecars`）→ 固定 `PlanActionBar` + `ConfirmArm`。
- 删除四个文件的 `<style scoped>`，按 Recipe 重写。

- [ ] **Step 4: 跑测试确认通过**

Run: `pnpm test tests/component/plan-detail-page.spec.ts tests/component/plan-summary-bar.spec.ts tests/component/plan-action-bar.spec.ts tests/component/confirm-arm.spec.ts tests/unit/migration-inventory.spec.ts && pnpm typecheck`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): rebuild plan detail console layout" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7: 计划账本簇迁移

**Files:**
- Modify: `frontend/src/components/plans/{PlanLedger,LedgerRow,SidecarChips,SeriesSidecars,PlanTaskStrip}.vue`
- Test: `plan-ledger.spec.ts`, `series-sidecars.spec.ts`, `sidecar-chips.spec.ts`, `plan-task-strip.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1: 扩充失败测试**

加入 `MIGRATED`；`plan-ledger.spec.ts` 断言表头/行仍存在，`plan-ledger` 根含 `rounded-xs border border-line`；`sidecar-chips` 断言 `badge` 类。

- [ ] **Step 2: 跑测试确认失败**

Run: `pnpm test tests/unit/migration-inventory.spec.ts tests/component/plan-ledger.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现**

按 Recipe 迁移五个文件；保留 `plan-row-*`、`ledger-before/after-label`、`plan-sidecar*`、`plan-series-*`；账本表格保留 `.data-table--cards`。

- [ ] **Step 4: 跑测试确认通过**

Run: `pnpm test tests/unit/migration-inventory.spec.ts tests/component/plan-ledger.spec.ts tests/component/series-sidecars.spec.ts tests/component/sidecar-chips.spec.ts tests/component/plan-task-strip.spec.ts && pnpm typecheck`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate plan ledger cluster" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 8: 计划辅助组件与列表页

**Files:**
- Modify: `frontend/src/components/plans/PlanCreateDialog.vue`, `frontend/src/pages/PlansPage.vue`
- Test: `plan-create-dialog.spec.ts`, `plans-page.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1: 扩充失败测试**

加入 `MIGRATED`；`plans-page.spec.ts` 断言表格 `table table-sm` 与 `plan-row-*` 仍在。

- [ ] **Step 2: 跑测试确认失败**

Run: `pnpm test tests/unit/migration-inventory.spec.ts tests/component/plans-page.spec.ts tests/component/plan-create-dialog.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现**

按 Recipe 迁移；PlansPage 保留筛选/分页/创建入口与所有 testid；PlanCreateDialog 保留 modal 行为。

- [ ] **Step 4: 跑测试确认通过**

Run: `pnpm test tests/unit/migration-inventory.spec.ts tests/component/plans-page.spec.ts tests/component/plan-create-dialog.spec.ts && pnpm typecheck`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate plans list and create dialog" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 9: 设置簇 A

**Files:**
- Modify: `frontend/src/components/settings/{AccountSettings,AppearanceSettings,SettingsSection,CacheSettings}.vue`
- Test: `settings-page.spec.ts`, `cache-settings.spec.ts`, `appearance-settings.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1–4** 同 Conversion Recipe：加入 `MIGRATED`；跑 `pnpm test tests/unit/migration-inventory.spec.ts tests/component/settings-page.spec.ts tests/component/cache-settings.spec.ts tests/component/appearance-settings.spec.ts`，先 FAIL 后 PASS；保留 username/password/cache/theme 控件与 testids。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate settings cluster A" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 10: 设置簇 B

**Files:**
- Modify: `frontend/src/components/settings/{ProviderSettingsForm,ProxySettingsForm,SecretField,SystemSettings}.vue`, `frontend/src/pages/SettingsPage.vue`
- Test: `provider-settings.spec.ts`, `secret-field.spec.ts`, `settings-page.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1–4** 同 Recipe；保留 provider/proxy/secret/system 的 testids 与保存行为；跑对应 specs 先 FAIL 后 PASS。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate settings cluster B" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 11: 任务簇

**Files:**
- Modify: `frontend/src/components/tasks/{TaskDrawer,TaskProgress}.vue`, `frontend/src/components/shell/ActivityPill.vue`, `frontend/src/pages/TasksPage.vue`
- Test: `task-drawer.spec.ts`, `task-progress.spec.ts`, `tasks-page.spec.ts`, `activity-pill.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1–4** 同 Recipe；保留 `task-row-*`、取消/重试/详情、进度语义；ActivityPill 的 4px 圆角改为 2px；跑 specs 先 FAIL 后 PASS。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate tasks and activity pill" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 12: 外壳浮层

**Files:**
- Modify: `frontend/src/components/shell/{CommandPalette,ShortcutsDialog}.vue`, `frontend/src/components/shell/AppShell.vue`
- Test: `command-palette.spec.ts`, `shortcuts-dialog.spec.ts`, `app-shell.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1–4** 同 Recipe；保留 ⌘K/`?` 行为、焦点与 testids；AppShell 的 skip link 改为工具类（`border-line-strong`、`rounded-xs`）。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate shell overlays" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 13: 媒体库编辑簇 A

**Files:**
- Modify: `frontend/src/components/libraries/{ChipListEditor,ExclusionsEditor,DangerZone,ScanDialog}.vue`
- Test: `exclusions-editor.spec.ts`, `scan-dialog.spec.ts`, `library-detail-page.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1–4** 同 Recipe；保留 chip/排除项/危险区/扫描的全部 testids 与 `:deep(.app-input)` 钩子。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate library editors A" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 14: 媒体库编辑簇 B

**Files:**
- Modify: `frontend/src/components/libraries/{TemplateEditor,LibrarySettingsDrawer}.vue`
- Test: `template-editor.spec.ts`, `library-settings-drawer.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1–4** 同 Recipe；保留模板变量/预览/警告与设置抽屉的全部 testids、保存行为。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate library editors B" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 15: 媒体库页面

**Files:**
- Modify: `frontend/src/components/media/SeriesTable.vue`, `frontend/src/pages/LibraryDetailPage.vue`, `frontend/src/pages/LibraryWizardPage.vue`
- Test: `series-table.spec.ts`, `library-detail-page.spec.ts`, `library-wizard-page.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1–4** 同 Recipe；保留 `.data-table--cards`、六个页签与 `?tab=`、向导 steps；删除三处死样式（shelf/card/track）顺带在本任务或 Task 17 处理。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate library pages" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 16: 媒体源与基础叶子

**Files:**
- Modify: `frontend/src/components/sources/{SourceFormDrawer,PreflightDialog}.vue`, `frontend/src/pages/SourcesPage.vue`, `frontend/src/components/base/{PathText,SourceStatus}.vue`
- Test: `source-form-drawer.spec.ts`, `preflight-dialog.spec.ts`, `sources-page.spec.ts`, `status-components.spec.ts`, `path-text.spec.ts`, `migration-inventory.spec.ts`

- [ ] **Step 1–4** 同 Recipe；保留 `source-row-*`、表单字段、预检路径与能力标签；SourcesPage 的 4px 矩阵块改 2px。

- [ ] **Step 5: 提交**

```bash
git commit -am "refactor(frontend): migrate sources and base leaves" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 17: 收尾清理与全量验收

**Files:**
- Modify: `frontend/src/styles/app.css`（删除 legacy 别名块与 `--radius-2`）、`frontend/src/styles/base.css`（改新 token/工具类）、`frontend/src/pages/DashboardPage.vue`、`LibrariesPage.vue`、`TasksPage.vue`、`DevTokensPage.vue`
- Test: 全量 + `migration-inventory.spec.ts`

- [ ] **Step 1: 写失败测试**

把 `DevTokensPage.vue` 与最后遗漏文件加入 `MIGRATED`；在 `tokens.spec.ts` 增加断言：`app.css` 不再包含 legacy 别名块（`--bg:`、`--surface-1:` 等）；`grep` 无 `--radius-2` 的渲染用法。

- [ ] **Step 2: 跑测试确认失败**

Run: `pnpm test tests/unit/migration-inventory.spec.ts tests/unit/tokens.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现**

- 删除 `DashboardPage` 的 `.dashboard__shelf*`、`LibrariesPage` 的 `.libraries-card*`、`TaskProgress` 的 track/bar 死样式。
- 删除 `app.css` 的 legacy 别名块；把 `base.css` 的 `var(--bg|--line|...)` 改为 `--color-*` / 工具类，保留其现有外观与 `.data-table--cards` 行为。
- 迁移 `DevTokensPage.vue`；把 3 处 4px 改为 2px。
- 更新 spec 的例外清单（如有）。

- [ ] **Step 4: 全量验证**

Run:
```bash
pnpm format
pnpm format:check
pnpm lint
pnpm typecheck
pnpm test
pnpm build
pnpm check:bundle
```
Expected: 全部通过；首屏 ≤250KB；审核/计划 ≤80KB。

- [ ] **Step 5: e2e 与截图**

Run（分开调用）：
```bash
E2E_BACKEND_PORT=18080 E2E_FRONTEND_PORT=15173 pnpm exec playwright test tests/e2e/assets.spec.ts --update-snapshots
E2E_BACKEND_PORT=18080 E2E_FRONTEND_PORT=15173 pnpm exec playwright test tests/e2e/review-state-filter.spec.ts
```
Expected: 通过；审核工作台与计划详情截图更新为控制台构图；390/768 无横向溢出、axe 0 serious/critical。

- [ ] **Step 6: 提交**

```bash
git commit -am "chore(frontend): finish console migration and remove legacy styles" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Slice Gates

- **Slice 1（Task 1–5）**：审核页单测 + `review.png` + axe。
- **Slice 2（Task 6–8）**：计划单测 + `plan-ledger.png` + axe。
- **Slice 3（Task 9–10）**：设置单测 + 设置截图。
- **Slice 4（Task 11–12）**：任务/外壳单测 + 移动导航检查。
- **Slice 5（Task 13–15）**：媒体库编辑/页面单测 + e2e。
- **Slice 6（Task 16–17）**：全量门禁 + 两个 e2e 文件 + 全站 grep。
