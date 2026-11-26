# 前端阶段 4：执行计划与撤销 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付阶段 4 的写入闭环：生成执行计划、计划列表、变更账本、草稿确认、执行、失败条目重试、撤销，以及只读媒体库的写入禁用。

**Architecture:** 在阶段 0–3 的 Vue Router、TanStack Query、Pinia 与 openapi-fetch 之上继续扩展。新增 `/plans` 与 `/plans/:id` 两个页面；列表筛选与当前媒体库写入 URL，账本筛选为页面本地状态。所有计划数据走 Query，计划 / 任务 SSE 只失效缓存；确认等待响应并更新缓存，执行 / 重试 / 撤销返回任务后由 SSE 与轮询更新进度。

**Tech Stack:** 沿用阶段 0–3：Vue 3.5.46 / Vue Router 5.5.1 / Pinia 4.1.0 / @tanstack/vue-query 5.108.4 / openapi-fetch 0.17.0 / vue-i18n 11.4.23 / Zod 4.6.7 / Reka UI 2.11.0 / Lucide / Vite 8.3.8 / TypeScript 5.9.3 / Vitest 5.1.1 / Playwright 1.65.1。阶段 4 不新增运行时依赖。

**Spec:** `docs/frontend-design.md` §5.8 执行计划列表、§5.9 执行计划详情、§11 实施顺序第 4 阶段；范围与设计决定以 2026-11-26 对话确认为准。

**执行前置：** 先提交本计划文档（`docs(frontend): add stage 4 implementation plan`），再按任务执行。

## Global Constraints

- 不新增运行时依赖；版本沿用上表。
- 同源部署，`credentials: "same-origin"`；CSRF Token 只在内存，写请求由阶段 0 的客户端中间件注入。
- 复用设计 token 与基础组件；不使用大圆角、渐变、柔和投影；状态不能只靠颜色表达。
- 不伪造能力：不显示冲突数、计划编辑、计划删除、撤销预览、批量计划；后端没有的接口不调用。
- 执行与撤销都要求 `LibraryOut.effective_writable === true`；只读库上二者必须禁用并说明原因（后端 `PermissionDenied`）。
- 确认（`POST /plans/{id}/confirm`）不写文件，只读库仍允许；执行与撤销才检查可写性。
- 账本行数来自 `PlanOut.items`；摘要条不显示 `summary.conflicts`。
- 时间用 `formatDateTime` / `RelativeTime`；路径用 `PathText`；数字用 `formatCount`。
- mutation 不自动重试；提交中禁用对应按钮，避免重复写入。
- 测试覆盖率阈值沿用阶段 0：行 / 函数 / 语句 ≥ 80%，分支 ≥ 70%。
- 入口 JS gzip < 250KB；`/plans/:id` 异步 chunk < 80KB gzip。
- 文案为中文；E2E 断言使用界面中文。
- 每个任务提交前额外运行 `pnpm typecheck`；失败先修复，不要带着类型错误提交。

## 范围与设计决定（2026-11-26 已确认）

- 计划列表使用全局分页接口 `GET /plans?library_id=&status=&page=&page_size=`，不再使用无分页的 `GET /libraries/:id/plans`。
- 账本剧集筛选使用 `PlanItemOut.series_id` / `series_title` 精确匹配，不再按路径推断。
- 不新增全局侧栏媒体库切换器；`/plans` 使用页内媒体库选择器，并把 `library_id` 写入 URL。
- 库详情保持现有分区结构，只在「最近计划」区加入生成 / 全部计划入口，不重构标签页。
- 只读媒体库同时禁用执行、重试与撤销（后端 `PermissionDenied`）；确认仍允许。
- 生成计划入口在库详情（模式选择）与审核详情（跳转）；计划列表本身不提供生成按钮。

## Review Focus

1. **`sidecars` 形状异常或含未知字段**：`PlanSidecars` 在 OpenAPI 中呈现为空对象，前端运行时 schema 必须容忍缺字段 / 多字段；缺字段退化为「—」，未知字段以 JSON 摘要展示，渲染不能崩溃。测试放在 Task 1 与 Task 3。
2. **计划条目缺少 `series_id` / `series_title` 或路径为 null**：剧集筛选、账本前后路径、产物 chips 必须显示「—」，不产生 `undefined`、不误分组。测试放在 Task 2 与 Task 3。
3. **只读媒体库上的已完成 / 部分成功计划**：执行、重试、撤销都必须禁用并显示原因，而不是隐藏或让后端失败。测试放在 Task 4、Task 6、Task 8。
4. **SSE 状态变化与用户动作竞争**：计划执行中 / 撤销中时动作按钮消失，重复点击被 `isPending` 拦截；执行完成后结果摘要与条目状态来自重新拉取的 `GET /plans/:id`。测试放在 Task 8。
5. **多剧集大账本与筛选组合**：状态 × 动作 × 剧集筛选可叠加，计数显示「显示 X / Y」，筛选无结果显示明确空状态。测试放在 Task 2、Task 3、Task 7。

---

## 文件结构

```
frontend/src/
  api/
    plans.ts                       # 扩展：详情、生成、确认、执行、撤销、重试
  domain/
    plan.ts                        # 计划 / 条目 / 产物运行时 schema 与类型
  lib/
    labels.ts                      # 计划标签键与条目状态语义色
    plan.ts                        # 动作可见性、账本筛选、摘要统计
    plan-filters.ts                # /plans 的 URL 筛选解析与序列化
  composables/
    usePlanGeneration.ts           # 轮询生成任务，成功后返回 plan_id
  components/
    plans/
      SidecarChips.vue             # NFO / 图片产物 chips
      PlanSummaryBar.vue           # 条目 / 动作 / 产物摘要
      LedgerRow.vue                # 单条 BEFORE / AFTER
      PlanLedger.vue               # 账本表格 + 状态 / 动作 / 剧集筛选
      ConfirmArm.vue               # 草稿确认的展开面板
      PlanActionBar.vue            # 确认 / 执行 / 重试 / 撤销按钮
      PlanTaskStrip.vue            # 执行中进度 + 查看任务 / 取消
      PlanCreateDialog.vue         # 生成计划（模式选择）
  pages/
    PlansPage.vue                  # /plans
    PlanDetailPage.vue             # /plans/:id
  router/index.ts                  # 新增两条路由
  navigation.ts                    # 「执行计划」导航项
  components/shell/SidebarNav.vue  # 计划导航徽标
  i18n/zh-CN.json                  # 阶段 4 文案
  pages/LibraryDetailPage.vue      # 生成入口 / 全部计划 / ?plan=new
  components/media/SeriesDetailPanel.vue # 「去生成执行计划」
  pages/ReviewPage.vue             # 转发生成入口
  pages/DashboardPage.vue          # 草稿计划深链
  pages/TasksPage.vue              # 任务行「查看计划」
  components/tasks/TaskDrawer.vue  # 任务抽屉「查看计划」
```

---

### Task 1: 计划领域模型、API、标签与文案

**Files:**
- Modify: `frontend/src/domain/plan.ts`
- Modify: `frontend/src/api/plans.ts`
- Modify: `frontend/src/lib/labels.ts`
- Modify: `frontend/src/i18n/zh-CN.json`
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`
- Test: `frontend/tests/unit/domain-plan.spec.ts`
- Test: `frontend/tests/unit/api-plans.spec.ts`
- Test: `frontend/tests/unit/i18n-stage4.spec.ts`
- Test: `frontend/tests/unit/labels.spec.ts`
- Test: `frontend/tests/unit/api-recent.spec.ts`
- Test: `frontend/tests/component/dashboard-page.spec.ts`
- Test: `frontend/tests/component/library-detail-page.spec.ts`

**Interfaces:**
- Produces: `PlanSummary`, `PlanDetail`, `PlanItem`, `PlanSidecars`, `PlanSidecarFile`, `PlanSidecarImage`, `PlanMode`, `PlanKind`, `PlanAction`, `PlanItemStatus` 类型与 `planSummarySchema`、`planDetailSchema`、`planItemSchema`、`planSidecarsSchema`、`PLAN_ITEM_STATUSES`。
- Produces: `getPlan(id, options?)`, `createPlan(libraryId, mode)`, `confirmPlan(id)`, `executePlan(id)`, `undoPlan(id)`, `retryFailedPlanItems(id)`。
- Produces: `planKindLabelKey`、`planModeLabelKey`、`planActionLabelKey`、`planItemStatusLabelKey`、`toneForPlanItemStatus`。
- Consumes: `taskDetailSchema`、`Task`、`PagedData`、`request`、`parseResponse`。

- [ ] **Step 1: 写计划 schema 的失败测试**

`frontend/tests/unit/domain-plan.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { planDetailSchema, planItemSchema } from "@/domain/plan";

const item = {
  id: 1,
  media_file_id: 4,
  action: "archive",
  status: "pending",
  src_path: "/tv/a.mkv",
  dst_path: "/tv/A (2020)/Season 01/a.mkv",
};

const detail = {
  id: 42,
  library_id: 3,
  mode: "archive",
  status: "draft",
  created_at_ms: 1,
};

describe("plan schemas", () => {
  it("fills defaults for a plan item with missing optional fields", () => {
    const parsed = planItemSchema.parse(item);
    expect(parsed).toMatchObject({
      series_id: null,
      series_title: null,
      error_message: null,
      sidecars: { episode_nfo: null, series_nfo: null, images: [] },
    });
  });

  it("keeps unknown sidecar fields without crashing", () => {
    const parsed = planItemSchema.parse({
      ...item,
      sidecars: { unexpected: { shape: true }, images: [{ kind: "poster", url: "u", dst: "/p.jpg" }] },
    });
    expect(parsed.sidecars.episode_nfo).toBeNull();
    expect(parsed.sidecars.images).toHaveLength(1);
  });

  it("fills defaults for a plan detail with missing optional fields", () => {
    const parsed = planDetailSchema.parse(detail);
    expect(parsed).toMatchObject({
      kind: "apply",
      undo_of_plan_id: null,
      confirmed_at_ms: null,
      executed_at_ms: null,
      undone_at_ms: null,
      summary: {},
      items: [],
    });
  });

  it("rejects unknown plan status", () => {
    expect(() => planDetailSchema.parse({ ...detail, status: "unknown" })).toThrow();
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/unit/domain-plan.spec.ts`

Expected: FAIL，`planDetailSchema` / `planItemSchema` 未导出或缺少字段。

- [ ] **Step 3: 实现 `frontend/src/domain/plan.ts`**

保留现有 `planModeSchema` 与 `planStatusSchema`，新增：

```ts
export const planKindSchema = z.enum(["apply", "undo"]);
export const planActionSchema = z.enum(["rename", "archive", "undo"]);
export const planItemStatusSchema = z.enum(["pending", "skipped", "succeeded", "failed", "undone"]);
export const PLAN_ITEM_STATUSES = planItemStatusSchema.options;

export const planCountsSchema = z.looseObject({
  items: z.number().int().optional(),
  rename: z.number().int().optional(),
  archive: z.number().int().optional(),
});

export const planSidecarFileSchema = z.looseObject({
  dst: z.string(),
  season: z.number().int().nullable().default(null),
  episode_start: z.number().int().nullable().default(null),
  episode_end: z.number().int().nullable().default(null),
});

export const planSidecarImageSchema = z.looseObject({
  kind: z.string(),
  url: z.string(),
  dst: z.string(),
});

export const planSidecarsSchema = z.looseObject({
  episode_nfo: planSidecarFileSchema.nullable().default(null),
  series_nfo: planSidecarFileSchema.nullable().default(null),
  images: z.array(planSidecarImageSchema).default([]),
});

export const planItemSchema = z.looseObject({
  id: z.number().int(),
  media_file_id: z.number().int(),
  series_id: z.number().int().nullable().default(null),
  series_title: z.string().nullable().default(null),
  action: planActionSchema,
  src_path: z.string().nullable().default(null),
  dst_path: z.string().nullable().default(null),
  sidecars: planSidecarsSchema.default({ episode_nfo: null, series_nfo: null, images: [] }),
  status: planItemStatusSchema,
  error_message: z.string().nullable().default(null),
});

export const planSummarySchema = z.looseObject({
  id: z.number().int(),
  library_id: z.number().int(),
  kind: planKindSchema.default("apply"),
  mode: planModeSchema,
  status: planStatusSchema,
  undo_of_plan_id: z.number().int().nullable().default(null),
  summary: planCountsSchema.default({}),
  created_at_ms: z.number().int(),
  confirmed_at_ms: z.number().int().nullable().default(null),
  executed_at_ms: z.number().int().nullable().default(null),
  undone_at_ms: z.number().int().nullable().default(null),
});

export const planDetailSchema = planSummarySchema.extend({
  items: z.array(planItemSchema).default([]),
});
```

类型：

```ts
export type PlanMode = z.infer<typeof planModeSchema>;
export type PlanStatus = z.infer<typeof planStatusSchema>;
export type PlanKind = z.infer<typeof planKindSchema>;
export type PlanAction = z.infer<typeof planActionSchema>;
export type PlanItemStatus = z.infer<typeof planItemStatusSchema>;
export type PlanCounts = z.infer<typeof planCountsSchema>;
export type PlanSidecarFile = z.infer<typeof planSidecarFileSchema>;
export type PlanSidecarImage = z.infer<typeof planSidecarImageSchema>;
export type PlanSidecars = z.infer<typeof planSidecarsSchema>;
export type PlanItem = z.infer<typeof planItemSchema>;
export type PlanSummary = z.infer<typeof planSummarySchema>;
export type PlanDetail = z.infer<typeof planDetailSchema>;
```

移除旧类型 `PlanSummarySummary`；把 `DashboardPage.vue` 与 `LibraryDetailPage.vue` 的 import / 标注改为 `PlanSummary`。

- [ ] **Step 4: 写 API 失败测试**

`frontend/tests/unit/api-plans.spec.ts`：

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { setCsrfToken } from "@/api/client";
import {
  confirmPlan,
  createPlan,
  executePlan,
  getPlan,
  retryFailedPlanItems,
  undoPlan,
} from "@/api/plans";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const plan = {
  id: 42,
  library_id: 3,
  kind: "apply",
  mode: "archive",
  status: "draft",
  undo_of_plan_id: null,
  summary: { items: 2, archive: 2 },
  created_at_ms: 1,
  confirmed_at_ms: null,
  executed_at_ms: null,
  undone_at_ms: null,
  items: [],
};

const task = { id: 9, type: "execute", status: "pending", progress: 0, created_at_ms: 1 };

afterEach(() => setCsrfToken(""));

describe("plan api", () => {
  it("gets a plan detail with defaults", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: plan }));
    vi.stubGlobal("fetch", fetchMock);
    const result = await getPlan(42);
    expect(result).toMatchObject({ id: 42, kind: "apply", items: [] });
    const url = new URL((fetchMock.mock.calls[0]![0] as Request).url);
    expect(url.pathname).toBe("/api/v1/plans/42");
  });

  it("creates a plan with the selected mode", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: task }));
    vi.stubGlobal("fetch", fetchMock);
    const created = await createPlan(3, "archive");
    expect(created.id).toBe(9);
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/libraries/3/plans");
    expect(request.method).toBe("POST");
    expect(await request.json()).toEqual({ mode: "archive" });
  });

  it("confirms and returns the updated plan", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ code: 0, data: { ...plan, status: "confirmed" } }));
    vi.stubGlobal("fetch", fetchMock);
    const result = await confirmPlan(42);
    expect(result.status).toBe("confirmed");
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/plans/42/confirm");
    expect(request.method).toBe("POST");
  });

  it.each([
    ["execute", executePlan, "/api/v1/plans/42/execute"],
    ["undo", undoPlan, "/api/v1/plans/42/undo"],
    ["retry-failed", retryFailedPlanItems, "/api/v1/plans/42/retry-failed"],
  ] as const)("posts %s and parses the task", async (_name, call, path) => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: task }));
    vi.stubGlobal("fetch", fetchMock);
    const result = await call(42);
    expect(result).toMatchObject({ id: 9, type: "execute", status: "pending" });
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe(path);
    expect(request.method).toBe("POST");
  });
});
```

- [ ] **Step 5: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/unit/api-plans.spec.ts`

Expected: FAIL，函数未导出。

- [ ] **Step 6: 实现 `frontend/src/api/plans.ts`**

```ts
export interface RequestOptions {
  signal?: AbortSignal;
}

export async function listPlanSummaries(
  params: PlanFilters = {},
  options: RequestOptions = {},
): Promise<PagedData<PlanSummary>>;

export async function getPlan(id: number, options: RequestOptions = {}): Promise<PlanDetail>;

export async function createPlan(libraryId: number, mode: PlanMode): Promise<Task>;

export async function confirmPlan(id: number): Promise<PlanDetail>;

export async function executePlan(id: number): Promise<Task>;

export async function undoPlan(id: number): Promise<Task>;

export async function retryFailedPlanItems(id: number): Promise<Task>;
```

要求：
- `listPlanSummaries` 用 `planSummarySchema`，把 `options.signal` 传给 `api.GET("/api/v1/plans", { params: { query }, signal })`。
- `getPlan` 用 `planDetailSchema` 解析 `GET /api/v1/plans/{plan_id}`。
- `createPlan` 发送 `{ mode }`，用 `taskDetailSchema` 解析 `Task`。
- `confirmPlan` 用 `planDetailSchema`。
- `executePlan` / `undoPlan` / `retryFailedPlanItems` 用 `taskDetailSchema`。

- [ ] **Step 7: 写标签与文案失败测试**

在 `frontend/tests/unit/labels.spec.ts` 增加：

```ts
import {
  planActionLabelKey,
  planItemStatusLabelKey,
  planKindLabelKey,
  planModeLabelKey,
  toneForPlanItemStatus,
} from "@/lib/labels";

it("maps plan labels", () => {
  expect(planKindLabelKey("apply")).toBe("plan.kind.apply");
  expect(planModeLabelKey("archive")).toBe("planMode.archive");
  expect(planActionLabelKey("rename")).toBe("plan.action.rename");
  expect(planItemStatusLabelKey("skipped")).toBe("plan.itemStatus.skipped");
  expect(toneForPlanItemStatus("succeeded")).toBe("success");
  expect(toneForPlanItemStatus("failed")).toBe("danger");
  expect(toneForPlanItemStatus("skipped")).toBe("warning");
  expect(toneForPlanItemStatus("undone")).toBe("muted");
});
```

`frontend/tests/unit/i18n-stage4.spec.ts` 断言以下键全部存在（值不等于键）：

```ts
const keys = [
  "nav.plans",
  "dashboard.viewPlan",
  "task.viewPlan",
  "review.generatePlan",
  "library.generatePlan",
  "library.allPlans",
  "plan.title",
  "plan.description",
  "plan.listTitle",
  "plan.listDescription",
  "plan.detailTitle",
  "plan.emptyTitle",
  "plan.emptyBody",
  "plan.emptyFilteredBody",
  "plan.noLibrariesTitle",
  "plan.noLibrariesBody",
  "plan.library",
  "plan.filters.status",
  "plan.filters.action",
  "plan.filters.series",
  "plan.filters.all",
  "plan.filters.allSeries",
  "plan.kind.apply",
  "plan.kind.undo",
  "plan.action.rename",
  "plan.action.archive",
  "plan.action.undo",
  "plan.itemStatus.pending",
  "plan.itemStatus.skipped",
  "plan.itemStatus.succeeded",
  "plan.itemStatus.failed",
  "plan.itemStatus.undone",
  "plan.actions.confirm",
  "plan.actions.execute",
  "plan.actions.retry",
  "plan.actions.undo",
  "plan.actions.cancelTask",
  "plan.actions.viewTask",
  "plan.badge",
  "plan.backToList",
  "plan.readOnlyUnknown",
  "plan.libraryError",
  "plan.result",
  "plan.summary.items",
  "plan.summary.rename",
  "plan.summary.archive",
  "plan.summary.nfo",
  "plan.summary.images",
  "plan.summary.note",
  "plan.sidecars.unknown",
  "plan.chain.undoOf",
  "plan.chain.original",
  "plan.confirmArm.body",
  "plan.confirmArm.checkbox",
  "plan.confirmArm.submit",
  "plan.confirm.title",
  "plan.confirm.body",
  "plan.confirm.done",
  "plan.execute.title",
  "plan.execute.body",
  "plan.execute.readOnlyTitle",
  "plan.execute.readOnlyBody",
  "plan.execute.started",
  "plan.retry.title",
  "plan.retry.body",
  "plan.retry.started",
  "plan.undo.title",
  "plan.undo.body",
  "plan.undo.readOnlyTitle",
  "plan.undo.readOnlyBody",
  "plan.undo.started",
  "plan.cancel.title",
  "plan.cancel.body",
  "plan.cancel.started",
  "plan.ledger.before",
  "plan.ledger.after",
  "plan.ledger.status",
  "plan.ledger.action",
  "plan.ledger.source",
  "plan.ledger.target",
  "plan.ledger.sidecars",
  "plan.ledger.error",
  "plan.ledger.shown",
  "plan.ledger.empty",
  "plan.ledger.noItems",
  "plan.create.title",
  "plan.create.description",
  "plan.create.mode",
  "plan.create.renameHint",
  "plan.create.archiveHint",
  "plan.create.readOnlyNote",
  "plan.create.submit",
  "plan.create.started",
  "plan.create.generating",
  "plan.create.ready",
  "plan.create.failed",
];
```

- [ ] **Step 8: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/unit/labels.spec.ts tests/unit/i18n-stage4.spec.ts`

Expected: FAIL，标签函数与文案键缺失。

- [ ] **Step 9: 实现标签与文案**

`labels.ts`：
- 从 `@/domain/plan` 导入并重导出 `PlanAction`、`PlanItemStatus`、`PlanKind`、`PlanMode`、`PlanStatus`；删除本地重复的 `PlanStatus` 联合类型。
- 实现 `planKindLabelKey`、`planModeLabelKey`、`planActionLabelKey`、`planItemStatusLabelKey`、`toneForPlanItemStatus`（pending/undone → muted，skipped → warning，succeeded → success，failed → danger）。

`zh-CN.json`：
- 在 `nav` 增加 `"plans": "执行计划"`。
- 在 `dashboard` 增加 `"viewPlan": "查看计划"`。
- 在 `task` 增加 `"viewPlan": "查看计划"`。
- 在 `review` 增加 `"generatePlan": "去生成执行计划"`。
- 在 `library` 增加 `"generatePlan": "生成执行计划"`、`"allPlans": "查看全部计划"`。
- 新增顶层 `plan` 对象，至少包含上列全部键。推荐文案：
  - `badge`: `"计划待处理 {count} 条"`
  - `result`: `"成功 {succeeded} · 跳过 {skipped} · 失败 {failed}"`
  - `readOnlyUnknown`: `"无法确认媒体库写入能力，写入动作已禁用。"`
  - `libraryError`: `"无法读取媒体库状态；写入动作已禁用。"`
  - `sidecars.unknown`: `"未知产物"`
  - `summary.note`: `"执行时逐条校验源文件大小与修改时间；冲突默认跳过，不覆盖。"`
  - `confirmArm.body`: `"确认只表示你同意这份变更清单；确认后仍不会写入文件。下一步才是执行。"`
  - `confirmArm.checkbox`: `"我已逐条查看变更"`
  - `confirmArm.submit`: `"确认这 {count} 条变更"`
  - `execute.body`: `"执行会移动 / 重命名文件并写入 NFO 与图片；执行时逐条校验源文件，目标已存在则默认跳过。"`
  - `undo.body`: `"将撤销 {count} 条；只删除本工具新建的 NFO / 图片 / 空目录；被外部修改的条目会跳过并报告。"`
  - `cancel.body`: `"取消会在当前条目完成后生效；已完成与已跳过的条目不会回滚。"`
  - `detailTitle`: `"执行计划"`（详情页渲染为「执行计划 #42」）
  - `create.description`: `"只生成计划，不写文件。确认与执行是两步。"`

- [ ] **Step 10: 更新旧测试 fixtures**

- `tests/unit/api-recent.spec.ts` 两个 plan fixture 补 `library_id`、`kind`。
- `tests/component/dashboard-page.spec.ts` 的 `PlanSummarySummary` 改为 `PlanSummary`，fixture 补 `kind: "apply"`。
- `tests/component/library-detail-page.spec.ts` 的 plan fixture 补 `library_id: 10`、`kind: "apply"`，类型改为 `PlanSummary`。
- 确认 `DashboardPage.vue` / `LibraryDetailPage.vue` 的类型 import 已更新。

- [ ] **Step 11: 运行本任务全部测试**

Run:

```bash
cd frontend
pnpm exec vitest run tests/unit/domain-plan.spec.ts tests/unit/api-plans.spec.ts tests/unit/i18n-stage4.spec.ts tests/unit/labels.spec.ts tests/unit/api-recent.spec.ts tests/component/dashboard-page.spec.ts tests/component/library-detail-page.spec.ts
```

Expected: 全部 PASS。

- [ ] **Step 12: 提交**

```bash
git add frontend/src/domain/plan.ts frontend/src/api/plans.ts frontend/src/lib/labels.ts frontend/src/i18n/zh-CN.json frontend/src/pages/DashboardPage.vue frontend/src/pages/LibraryDetailPage.vue frontend/tests/unit/domain-plan.spec.ts frontend/tests/unit/api-plans.spec.ts frontend/tests/unit/i18n-stage4.spec.ts frontend/tests/unit/labels.spec.ts frontend/tests/unit/api-recent.spec.ts frontend/tests/component/dashboard-page.spec.ts frontend/tests/component/library-detail-page.spec.ts
git commit -m "feat(frontend): add plan domain model and api" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: 计划动作可见性、账本筛选与 URL 筛选

**Files:**
- Create: `frontend/src/lib/plan.ts`
- Create: `frontend/src/lib/plan-filters.ts`
- Test: `frontend/tests/unit/plan-helpers.spec.ts`
- Test: `frontend/tests/unit/plan-filters.spec.ts`

**Interfaces:**
- Produces: `PlanActionAvailability`、`planActionAvailability(plan, options)`、`PlanItemFilters`、`filterPlanItems(items, filters)`、`planSeriesOptions(items)`、`planItemCounts(items)`、`planSidecarCounts(items)`、`pathBasename(path)`。
- Produces: `PlanListFilters`、`parsePlanFilters(query)`、`planFilterQuery(filters)`、`changePlanFilters(filters, patch)`。
- Consumes: Task 1 的 `PlanSummary`、`PlanItem`、`PlanAction`、`PlanItemStatus`、`PlanStatus`、`PLAN_ITEM_STATUSES`。

- [ ] **Step 1: 写动作可见性测试**

`frontend/tests/unit/plan-helpers.spec.ts` 至少包含：

```ts
import { describe, expect, it } from "vitest";
import { planActionAvailability } from "@/lib/plan";

const plan = (status: string, kind = "apply") => ({ status, kind }) as never;

describe("planActionAvailability", () => {
  it("allows confirmation for drafts even when read-only", () => {
    expect(planActionAvailability(plan("draft"), { readOnly: true })).toMatchObject({
      canConfirm: true,
      canExecute: false,
      canUndo: false,
      primary: "confirm",
    });
  });

  it("requires a confirmed plan before execute", () => {
    expect(planActionAvailability(plan("confirmed"), { readOnly: false })).toMatchObject({
      canConfirm: false,
      canExecute: true,
      canRetryFailed: false,
      canUndo: false,
      primary: "execute",
    });
    expect(planActionAvailability(plan("confirmed"), { readOnly: true }).primary).toBeNull();
  });

  it("uses retry-failed as the primary action for partial and failed plans", () => {
    for (const status of ["partial", "failed"] as const) {
      expect(planActionAvailability(plan(status), { readOnly: false })).toMatchObject({
        canExecute: false,
        canRetryFailed: true,
        primary: "retryFailed",
      });
    }
  });

  it("allows undo for completed and partial plans only", () => {
    expect(planActionAvailability(plan("completed"), { readOnly: false })).toMatchObject({
      canUndo: true,
      primary: "undo",
    });
    expect(planActionAvailability(plan("partial"), { readOnly: false }).canUndo).toBe(true);
    expect(planActionAvailability(plan("failed"), { readOnly: false }).canUndo).toBe(false);
    expect(planActionAvailability(plan("completed"), { readOnly: true }).canUndo).toBe(false);
  });

  it("never exposes actions for undo plans or terminal running states", () => {
    for (const status of ["draft", "completed", "undoing", "undone"]) {
      const result = planActionAvailability(plan(status, "undo"), { readOnly: false });
      expect(result).toMatchObject({
        canConfirm: false,
        canExecute: false,
        canRetryFailed: false,
        canUndo: false,
        primary: null,
      });
    }
  });
});
```

- [ ] **Step 2: 写筛选与统计测试**

同一文件增加：

```ts
import {
  filterPlanItems,
  pathBasename,
  planItemCounts,
  planSeriesOptions,
  planSidecarCounts,
} from "@/lib/plan";

const items = [
  {
    id: 1,
    series_id: 7,
    series_title: "Show",
    action: "archive",
    status: "succeeded",
    src_path: "/tv/Show.S01E01.mkv",
    dst_path: "/tv/Show/Season 01/Show.S01E01.mkv",
    sidecars: { episode_nfo: { dst: "/tv/Show/Season 01/Show.S01E01.nfo" }, series_nfo: null, images: [] },
  },
  {
    id: 2,
    series_id: 7,
    series_title: "Show",
    action: "archive",
    status: "failed",
    src_path: "/tv/Show.S01E02.mkv",
    dst_path: null,
    sidecars: { episode_nfo: null, series_nfo: { dst: "/tv/Show/tvshow.nfo" }, images: [{ kind: "poster", url: "u", dst: "/tv/Show/poster.jpg" }] },
  },
  {
    id: 3,
    series_id: null,
    series_title: null,
    action: "rename",
    status: "skipped",
    src_path: null,
    dst_path: null,
    sidecars: { episode_nfo: null, series_nfo: null, images: [] },
  },
] as never;

it("combines status, action and series filters", () => {
  expect(filterPlanItems(items, { status: "succeeded" })).toHaveLength(1);
  expect(filterPlanItems(items, { action: "rename" })).toHaveLength(1);
  expect(filterPlanItems(items, { seriesId: 7 })).toHaveLength(2);
  expect(filterPlanItems(items, { status: "failed", seriesId: 7 })).toHaveLength(1);
  expect(filterPlanItems(items, { seriesId: 99 })).toHaveLength(0);
});

it("builds exact series options and counts", () => {
  expect(planSeriesOptions(items)).toEqual([{ id: 7, title: "Show" }]);
  expect(planItemCounts(items)).toEqual({ pending: 0, skipped: 1, succeeded: 1, failed: 1, undone: 0 });
  expect(planSidecarCounts(items)).toEqual({ nfo: 2, images: 1 });
});

it("extracts basenames and tolerates null paths", () => {
  expect(pathBasename("/tv/Show/tvshow.nfo")).toBe("tvshow.nfo");
  expect(pathBasename(null)).toBe("");
  expect(pathBasename("/")).toBe("");
});
```

- [ ] **Step 3: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/unit/plan-helpers.spec.ts`

Expected: FAIL，`@/lib/plan` 不存在。

- [ ] **Step 4: 实现 `frontend/src/lib/plan.ts`**

动作规则：
- `kind !== "apply"`：全部 false，`primary = null`。
- `canConfirm = status === "draft"`（与可写性无关）。
- `canExecute = !readOnly && status === "confirmed"`。
- `canRetryFailed = !readOnly && (status === "partial" || status === "failed")`。
- `canUndo = !readOnly && (status === "completed" || status === "partial")`。
- `primary`：draft → `confirm`；confirmed → `execute`（不可写时 null）；partial / failed → `retryFailed`（不可写时 null）；completed → `undo`（不可写时 null）；其余 null。

筛选与统计：
- `filterPlanItems` 逐项匹配已定义的 `status` / `action` / `seriesId`；未定义的条件忽略。
- `planSeriesOptions` 只收 `series_id !== null`，按 id 去重，标题取 `series_title?.trim() || "#" + id`，用 `localeCompare("zh-CN")` 排序。
- `planItemCounts` 返回五个状态计数。
- `planSidecarCounts`：每条 `episode_nfo` / `series_nfo` 各计 1 个 NFO，`images.length` 累加。
- `pathBasename` 按 `/` 切分取最后一个非空段；null / 空 / `/` 返回 `""`。

- [ ] **Step 5: 写 URL 筛选测试**

`frontend/tests/unit/plan-filters.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { changePlanFilters, parsePlanFilters, planFilterQuery } from "@/lib/plan-filters";

describe("plan list filters", () => {
  it("parses known values and defaults", () => {
    expect(parsePlanFilters({})).toEqual({ page: 1, page_size: 50 });
    expect(
      parsePlanFilters({ library_id: "3", status: "partial", page: "2", page_size: "100" }),
    ).toEqual({ library_id: 3, status: "partial", page: 2, page_size: 100 });
  });

  it("drops invalid status, library and page sizes", () => {
    expect(parsePlanFilters({ status: "nope", library_id: "x", page: "0", page_size: "7" })).toEqual({
      page: 1,
      page_size: 50,
    });
  });

  it("serializes only non-default values", () => {
    expect(planFilterQuery({ page: 1, page_size: 50 })).toEqual({});
    expect(planFilterQuery({ library_id: 3, status: "draft", page: 2, page_size: 100 })).toEqual({
      library_id: 3,
      status: "draft",
      page: 2,
      page_size: 100,
    });
  });

  it("resets page when library or status changes", () => {
    expect(
      changePlanFilters({ library_id: 3, status: "draft", page: 4, page_size: 50 }, { status: "partial" }),
    ).toMatchObject({ status: "partial", page: 1 });
    expect(
      changePlanFilters({ library_id: 3, page: 4, page_size: 50 }, { library_id: 4 }),
    ).toMatchObject({ library_id: 4, page: 1 });
  });
});
```

- [ ] **Step 6: 运行测试确认失败并实现 `frontend/src/lib/plan-filters.ts`**

Run: `cd frontend && pnpm exec vitest run tests/unit/plan-filters.spec.ts`

Expected: FAIL，模块不存在。

实现要求：
- `PAGE_SIZES = [50, 100, 200] as const`，`library_id` / `page` 必须为正整数；`status` 必须是 `planStatusSchema.options` 之一。
- `planFilterQuery` 省略 `page === 1`、`page_size === 50` 与 undefined。
- `changePlanFilters` 在 `library_id` 或 `status` 变化时把 `page` 重置为 1；保留 `page_size`。

- [ ] **Step 7: 运行本任务测试**

Run: `cd frontend && pnpm exec vitest run tests/unit/plan-helpers.spec.ts tests/unit/plan-filters.spec.ts`

Expected: PASS。

- [ ] **Step 8: 提交**

```bash
git add frontend/src/lib/plan.ts frontend/src/lib/plan-filters.ts frontend/tests/unit/plan-helpers.spec.ts frontend/tests/unit/plan-filters.spec.ts
git commit -m "feat(frontend): add plan ledger helpers and filters" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: 账本展示组件

**Files:**
- Create: `frontend/src/components/plans/SidecarChips.vue`
- Create: `frontend/src/components/plans/PlanSummaryBar.vue`
- Create: `frontend/src/components/plans/LedgerRow.vue`
- Create: `frontend/src/components/plans/PlanLedger.vue`
- Test: `frontend/tests/component/sidecar-chips.spec.ts`
- Test: `frontend/tests/component/plan-summary-bar.spec.ts`
- Test: `frontend/tests/component/plan-ledger.spec.ts`

**Interfaces:**
- `SidecarChips` props `{ sidecars: PlanSidecars }`；根 `data-testid="plan-sidecars"`。
- `PlanSummaryBar` props `{ plan: PlanDetail }`；根 `data-testid="plan-summary"`。
- `LedgerRow` props `{ index: number; item: PlanItem }`；根 `data-testid="plan-row-${item.id}"`。
- `PlanLedger` props `{ plan: PlanDetail }`；根 `data-testid="plan-ledger"`；内部筛选 testid：`plan-filter-status`、`plan-filter-action`、`plan-filter-series`、`plan-ledger-count`。
- Consumes Task 2 的 `filterPlanItems`、`planSeriesOptions`、`planSidecarCounts`、`pathBasename`；Task 1 的标签函数与 `PLAN_ITEM_STATUSES`。

- [ ] **Step 1: 写 `SidecarChips` 与摘要条失败测试**

`sidecar-chips.spec.ts`：

```ts
const sidecars = {
  episode_nfo: { dst: "/tv/Show/Season 01/Show.S01E01.nfo" },
  series_nfo: { dst: "/tv/Show/tvshow.nfo" },
  images: [{ kind: "poster", url: "u", dst: "/tv/Show/poster.jpg" }],
};

it("renders one chip per sidecar and falls back to a dash", () => {
  const wrapper = mount(SidecarChips, { props: { sidecars }, global: { plugins: [i18n] } });
  expect(wrapper.text()).toContain("Show.S01E01.nfo");
  expect(wrapper.text()).toContain("tvshow.nfo");
  expect(wrapper.text()).toContain("poster.jpg");
  expect(wrapper.findAll('[data-testid="plan-sidecar"]')).toHaveLength(3);
});

it("renders a dash when no sidecars exist", () => {
  const wrapper = mount(SidecarChips, {
    props: { sidecars: { episode_nfo: null, series_nfo: null, images: [] } },
    global: { plugins: [i18n] },
  });
  expect(wrapper.text()).toContain("—");
});

it("shows unknown sidecar fields as a JSON summary instead of crashing", () => {
  const wrapper = mount(SidecarChips, {
    props: { sidecars: { unexpected: { shape: true } } as never },
    global: { plugins: [i18n] },
  });
  expect(wrapper.text()).toContain("未知产物");
  expect(wrapper.text()).toContain("unexpected");
});
```

`plan-summary-bar.spec.ts`：

```ts
it("summarizes items, actions and sidecar counts without inventing conflicts", () => {
  const wrapper = mount(PlanSummaryBar, { props: { plan }, global: { plugins: [i18n] } });
  expect(wrapper.get('[data-testid="plan-summary"]').text()).toContain("条目 3");
  expect(wrapper.text()).toContain("整理归档 2");
  expect(wrapper.text()).toContain("NFO 2");
  expect(wrapper.text()).toContain("图片 1");
  expect(wrapper.text()).not.toContain("冲突数");
});

it("falls back to item counts when summary counts are missing", () => {
  const wrapper = mount(PlanSummaryBar, {
    props: { plan: { ...plan, summary: {}, items: plan.items } },
    global: { plugins: [i18n] },
  });
  expect(wrapper.text()).toContain("条目 3");
});
```

`plan` fixture 至少 3 条：两条 archive、一条 rename；sidecars 合计 NFO 2、图片 1。

- [ ] **Step 2: 运行确认失败并实现两个组件**

Run: `cd frontend && pnpm exec vitest run tests/component/sidecar-chips.spec.ts tests/component/plan-summary-bar.spec.ts`

Expected: FAIL。

实现要求：
- `SidecarChips` 依次输出 `episode_nfo`、`series_nfo`、`images`，chip 文本为 `pathBasename(dst)`；空 `dst` 用 `t("plan.summary.nfo")`；每项 `data-testid="plan-sidecar"`；无产物时输出 `—`。已知键之外的字段放在 `data-testid="plan-sidecar-unknown"` 的 `<details>` 中，摘要文案 `plan.sidecars.unknown`，内容为 `JSON.stringify`；不崩溃。
- `PlanSummaryBar`：
  - `items = plan.summary.items ?? plan.items.length`
  - `rename = plan.summary.rename ?? plan.items.filter(action === "rename").length`
  - `archive = plan.summary.archive ?? ...`
  - NFO / 图片来自 `planSidecarCounts(plan.items)`。
  - 输出 `t("plan.summary.items", {count})` 等，最后一行 `t("plan.summary.note")`。

- [ ] **Step 3: 写账本失败测试**

`plan-ledger.spec.ts`：

```ts
it("renders before and after paths, status, action and sidecars", () => {
  const wrapper = mount(PlanLedger, { props: { plan }, global: { plugins: [i18n] } });
  expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(3);
  const first = wrapper.get('[data-testid="plan-row-1"]');
  expect(first.text()).toContain("/tv/Show.S01E01.mkv");
  expect(first.text()).toContain("/tv/Show/Season 01/Show.S01E01.mkv");
  expect(first.text()).toContain("已完成");
  expect(first.text()).toContain("归档");
  expect(first.text()).toContain("Show.S01E01.nfo");
});

it("filters by status, action and series and shows the visible count", () => {
  const wrapper = mount(PlanLedger, { props: { plan }, global: { plugins: [i18n] } });
  await wrapper.get('[data-testid="plan-filter-status"]').setValue("failed");
  expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(1);
  expect(wrapper.get('[data-testid="plan-ledger-count"]').text()).toContain("显示 1 / 3");

  await wrapper.get('[data-testid="plan-filter-action"]').setValue("rename");
  expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(0);
  expect(wrapper.text()).toContain("没有符合筛选的条目");

  await wrapper.get('[data-testid="plan-filter-status"]').setValue("");
  await wrapper.get('[data-testid="plan-filter-action"]').setValue("");
  await wrapper.get('[data-testid="plan-filter-series"]').setValue("7");
  expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(2);
});

it("shows a dash for missing paths, missing series and a visible error", () => {
  const item = {
    ...plan.items[1],
    series_id: null,
    series_title: null,
    src_path: null,
    dst_path: null,
    error_message: "目标已存在",
  };
  const wrapper = mount(PlanLedger, {
    props: { plan: { ...plan, items: [item] } },
    global: { plugins: [i18n] },
  });
  expect(wrapper.text()).toContain("—");
  expect(wrapper.text()).toContain("目标已存在");
});
```

- [ ] **Step 4: 运行确认失败并实现 `LedgerRow.vue` 与 `PlanLedger.vue`**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-ledger.spec.ts`

Expected: FAIL。

实现要求：
- `LedgerRow` 使用 `StatusBadge`（`toneForPlanItemStatus` + `planItemStatusLabelKey`），动作用 `planActionLabelKey`；BEFORE/AFTER 两列，路径用 `PathText`，null 显示「—」；产物 `SidecarChips`；错误 `item.error_message` 始终可见（不折叠）。
- `LedgerRow` 中「执行前 / 执行后」标签常驻 DOM（`data-testid="ledger-before-label"` / `ledger-after-label`），CSS 在 ≥960px 隐藏标签、<960px 显示并上下堆叠。**标签文字不得用 `aria-hidden` 隐藏。**
- `PlanLedger`：
  - 标题行显示 `plan.ledger.shown`（shown/total）。
  - 三个 `<select>`：状态（全部 + `PLAN_ITEM_STATUSES`）、动作（全部 + rename/archive/undo）、剧集（全部 + `planSeriesOptions`）。
  - 筛选变化不清空彼此；序号按当前可见行从 1 开始。
  - 无条目显示 `plan.ledger.noItems`；筛选后无结果显示 `plan.ledger.empty`。
  - 表头在桌面为 BEFORE / AFTER；窄屏可隐藏表头，但标签仍在行内。

- [ ] **Step 5: 运行本任务测试**

Run: `cd frontend && pnpm exec vitest run tests/component/sidecar-chips.spec.ts tests/component/plan-summary-bar.spec.ts tests/component/plan-ledger.spec.ts`

Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/components/plans/SidecarChips.vue frontend/src/components/plans/PlanSummaryBar.vue frontend/src/components/plans/LedgerRow.vue frontend/src/components/plans/PlanLedger.vue frontend/tests/component/sidecar-chips.spec.ts frontend/tests/component/plan-summary-bar.spec.ts frontend/tests/component/plan-ledger.spec.ts
git commit -m "feat(frontend): add plan ledger components" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: 计划动作组件

**Files:**
- Create: `frontend/src/components/plans/ConfirmArm.vue`
- Create: `frontend/src/components/plans/PlanActionBar.vue`
- Create: `frontend/src/components/plans/PlanTaskStrip.vue`
- Test: `frontend/tests/component/confirm-arm.spec.ts`
- Test: `frontend/tests/component/plan-action-bar.spec.ts`
- Test: `frontend/tests/component/plan-task-strip.spec.ts`

**Interfaces:**
- `ConfirmArm` props `{ count: number; busy?: boolean }`；emits `confirm: []`、`cancel: []`；根 `data-testid="confirm-arm"`，checkbox `confirm-arm-checkbox`，提交 `confirm-arm-submit`，取消 `confirm-arm-cancel`。
- `PlanActionBar` props `{ plan: PlanDetail; readOnly: boolean; writableKnown: boolean; readOnlyReason: string; busy?: boolean }`；emits `confirm`、`execute`、`retryFailed`、`undo`；按钮 testid：`plan-action-confirm`、`plan-action-execute`、`plan-action-retry`、`plan-action-undo`。
- `PlanTaskStrip` props `{ task: TaskSummary; canCancel: boolean; busy?: boolean }`；emits `view`、`cancel`；根 `data-testid="plan-task-strip"`，按钮 `plan-task-view`、`plan-task-cancel`。
- Consumes Task 2 的 `planActionAvailability`；`TaskProgress`。

- [ ] **Step 1: 写 `ConfirmArm` 失败测试**

```ts
it("requires the checkbox before confirming", async () => {
  const wrapper = mount(ConfirmArm, { props: { count: 128 }, global: { plugins: [i18n] } });
  expect(wrapper.text()).toContain("确认只表示你同意这份变更清单");
  expect(wrapper.get('[data-testid="confirm-arm-submit"]').attributes("disabled")).toBeDefined();
  await wrapper.get('[data-testid="confirm-arm-checkbox"]').setValue(true);
  await wrapper.get('[data-testid="confirm-arm-submit"]').trigger("click");
  expect(wrapper.emitted("confirm")).toHaveLength(1);
});

it("disables submit while busy", () => {
  const wrapper = mount(ConfirmArm, { props: { count: 2, busy: true }, global: { plugins: [i18n] } });
  expect(wrapper.get('[data-testid="confirm-arm-submit"]').attributes("disabled")).toBeDefined();
});
```

- [ ] **Step 2: 运行确认失败并实现 `ConfirmArm.vue`**

Run: `cd frontend && pnpm exec vitest run tests/component/confirm-arm.spec.ts`

Expected: FAIL。

实现要求：内部 `checked` ref；`canConfirm = checked && !busy && !submitted`；点击后立即把本地 `submitted` 置 true 再 emit `confirm`，`busy` 回落后重置，防止同一轮双击重复提交；提交按钮文本 `t("plan.confirmArm.submit", { count })`；取消 emit `cancel`。复选框使用原生 `<input type="checkbox">`，label 文本 `plan.confirmArm.checkbox`。

- [ ] **Step 3: 写 `PlanActionBar` 失败测试**

```ts
const base = { id: 42, library_id: 3, kind: "apply", mode: "archive", summary: {}, items: [], created_at_ms: 1 };

it("shows confirm for a draft even when read-only", () => {
  const wrapper = mountBar({ ...base, status: "draft" }, { readOnly: true, writableKnown: true });
  expect(wrapper.get('[data-testid="plan-action-confirm"]').exists()).toBe(true);
  expect(wrapper.find('[data-testid="plan-action-execute"]').exists()).toBe(false);
});

it("shows execute for a confirmed writable plan", () => {
  const wrapper = mountBar({ ...base, status: "confirmed" }, { readOnly: false, writableKnown: true });
  expect(wrapper.get('[data-testid="plan-action-execute"]').exists()).toBe(true);
  expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled")).toBeUndefined();
});

it("disables execute with the read-only reason", () => {
  const wrapper = mountBar({ ...base, status: "confirmed" }, { readOnly: true, writableKnown: true, readOnlyReason: "驱动只读" });
  const button = wrapper.get('[data-testid="plan-action-execute"]');
  expect(button.attributes("disabled")).toBeDefined();
  expect(button.attributes("title")).toBe("驱动只读");
});

it("shows retry and undo for partial plans", () => {
  const wrapper = mountBar({ ...base, status: "partial" }, { readOnly: false, writableKnown: true });
  expect(wrapper.get('[data-testid="plan-action-retry"]').exists()).toBe(true);
  expect(wrapper.get('[data-testid="plan-action-undo"]').exists()).toBe(true);
});

it("shows undo for completed plans and nothing for undo plans", () => {
  const completed = mountBar({ ...base, status: "completed" }, { readOnly: false, writableKnown: true });
  expect(completed.get('[data-testid="plan-action-undo"]').exists()).toBe(true);
  const undoPlan = mountBar({ ...base, kind: "undo", status: "undone" }, { readOnly: false, writableKnown: true });
  expect(undoPlan.findAll("button")).toHaveLength(0);
});

it("disables write actions while library writability is unknown", () => {
  const wrapper = mountBar({ ...base, status: "confirmed" }, { readOnly: false, writableKnown: false });
  expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled")).toBeDefined();
  expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("title")).toBe("无法确认媒体库写入能力，写入动作已禁用。");
});

it("disables actions while a mutation is pending", () => {
  const wrapper = mountBar({ ...base, status: "confirmed" }, { readOnly: false, writableKnown: true, busy: true });
  expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled")).toBeDefined();
});
```

- [ ] **Step 4: 运行确认失败并实现 `PlanActionBar.vue`**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-action-bar.spec.ts`

Expected: FAIL。

实现要求：
- 用 `planActionAvailability(plan, { readOnly: !writableKnown || readOnly })` 决定渲染与禁用。
- 确认按钮始终可用（除 `busy`）；执行 / 重试 / 撤销在 readOnly 或 writability 未知时渲染为 disabled，`title` 分别为 `readOnlyReason` 或 `t("plan.readOnlyUnknown")`。
- 按钮文案 `plan.actions.*`；执行/重试为主按钮（`variant="primary"`），撤销为 `variant="danger"`。
- partial 同时渲染重试（主）与撤销；completed 只渲染撤销。

- [ ] **Step 5: 写 `PlanTaskStrip` 失败测试**

```ts
it("shows progress and exposes view and cancel", async () => {
  const wrapper = mount(PlanTaskStrip, {
    props: { task, canCancel: true },
    global: { plugins: [i18n] },
  });
  expect(wrapper.get('[data-testid="plan-task-strip"]').text()).toContain("50%");
  await wrapper.get('[data-testid="plan-task-view"]').trigger("click");
  await wrapper.get('[data-testid="plan-task-cancel"]').trigger("click");
  expect(wrapper.emitted("view")).toHaveLength(1);
  expect(wrapper.emitted("cancel")).toHaveLength(1);
});

it("hides cancel when the task cannot be cancelled", () => {
  const wrapper = mount(PlanTaskStrip, { props: { task: { ...task, status: "succeeded" }, canCancel: false }, global: { plugins: [i18n] } });
  expect(wrapper.find('[data-testid="plan-task-cancel"]').exists()).toBe(false);
});
```

- [ ] **Step 6: 运行确认失败并实现 `PlanTaskStrip.vue`**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-task-strip.spec.ts`

Expected: FAIL。

实现要求：渲染 `TaskProgress`（`task.progress/status/counts/cancel_requested`），按钮 `plan.actions.viewTask` 与 `plan.actions.cancelTask`；`canCancel` 为 false 或 `busy` 时隐藏 / 禁用取消。

- [ ] **Step 7: 运行本任务测试**

Run: `cd frontend && pnpm exec vitest run tests/component/confirm-arm.spec.ts tests/component/plan-action-bar.spec.ts tests/component/plan-task-strip.spec.ts`

Expected: PASS。

- [ ] **Step 8: 提交**

```bash
git add frontend/src/components/plans/ConfirmArm.vue frontend/src/components/plans/PlanActionBar.vue frontend/src/components/plans/PlanTaskStrip.vue frontend/tests/component/confirm-arm.spec.ts frontend/tests/component/plan-action-bar.spec.ts frontend/tests/component/plan-task-strip.spec.ts
git commit -m "feat(frontend): add plan action components" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: 生成计划对话框与生成任务跟踪

**Files:**
- Create: `frontend/src/components/plans/PlanCreateDialog.vue`
- Create: `frontend/src/composables/usePlanGeneration.ts`
- Test: `frontend/tests/component/plan-create-dialog.spec.ts`
- Test: `frontend/tests/component/plan-generation.spec.ts`

**Interfaces:**
- `PlanCreateDialog` props `{ open: boolean; library: Library }`；emits `update:open`、`started: [task: Task]`；testid：`plan-create-form`、`plan-mode`、`plan-create-submit`、`plan-create-cancel`。
- `usePlanGeneration(options: { onReady: (planId: number) => void })` 返回 `{ taskId: Readonly<Ref<number | null>>; start(taskId: number): void; stop(): void }`。
- Consumes `createPlan`、`getTask`、`queryKeys.task`、`planIdForTask`、`Drawer`、`SegmentedControl`、`Banner`、`AppButton`。

- [ ] **Step 1: 写对话框失败测试**

```ts
it("submits the selected mode and emits the created task", async () => {
  const task = { id: 9, type: "plan", status: "pending", progress: 0, created_at_ms: 1 } as Task;
  vi.mocked(plansApi.createPlan).mockResolvedValue(task);
  const { wrapper, pinia } = await mountDialog();
  chooseMode("archive");
  await submitForm();
  expect(plansApi.createPlan).toHaveBeenCalledWith(3, "archive");
  expect(wrapper.emitted("started")?.[0]).toEqual([task]);
  expect(useToastStore(pinia).toasts.map((item) => item.message)).toContain("计划生成任务已创建");
});

it("shows read-only guidance without disabling generation", async () => {
  await mountDialog({ effective_writable: false, read_only_reason: "驱动只读" });
  expect(document.body.textContent).toContain("可以生成和确认计划，但不能执行");
  expect(
    document.querySelector<HTMLButtonElement>('[data-testid="plan-create-submit"]')!.disabled,
  ).toBe(false);
});

it("shows the backend error and keeps the dialog open", async () => {
  vi.mocked(plansApi.createPlan).mockRejectedValue(new AppError(40001, "没有可执行的文件", 400));
  const { wrapper } = await mountDialog();
  await submitForm();
  expect(document.body.textContent).toContain("没有可执行的文件");
  expect(wrapper.emitted("started")).toBeUndefined();
});
```

测试辅助（Drawer 使用 Portal，全部查询走 `document`）：

```ts
async function mountDialog(overrides: Partial<Library> = {}) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(PlanCreateDialog, {
    props: { open: true, library: { ...library, ...overrides } },
    global: { plugins: [i18n, pinia] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, pinia };
}

function chooseMode(mode: string): void {
  const input = document.querySelector<HTMLInputElement>(`input[value="${mode}"]`);
  if (!input) throw new Error(`mode input ${mode} missing`);
  input.checked = true;
  input.dispatchEvent(new Event("change", { bubbles: true }));
}

async function submitForm(): Promise<void> {
  const form = document.querySelector<HTMLFormElement>('[data-testid="plan-create-form"]');
  if (!form) throw new Error("plan create form missing");
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await flushPromises();
}
```

- [ ] **Step 2: 运行确认失败并实现 `PlanCreateDialog.vue`**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-create-dialog.spec.ts`

Expected: FAIL。

实现要求：
- 使用 `Drawer`，标题 `plan.create.title`，描述 `plan.create.description`。
- `SegmentedControl` 的 `modelValue` 为 `"rename_in_place" | "archive"`，初值 `"rename_in_place"`；打开或库变化时重置。
- 提示文案随模式切换（`plan.create.renameHint` / `archiveHint`）。
- 只读库显示 `Banner tone="warning"` 与 `plan.create.readOnlyNote`，但按钮可用。
- 提交中 `AppButton :loading`，防重复提交；成功后 `toast.push("success", t("plan.create.started"))`、emit `started`、emit `update:open false`；失败显示 `translateError` 文本。

- [ ] **Step 3: 写生成跟踪失败测试**

`plan-generation.spec.ts` 使用一个 host 组件：

```ts
const Host = defineComponent({
  setup() {
    const ready = vi.fn();
    const generation = usePlanGeneration({ onReady: ready });
    return { generation, ready };
  },
  template: `<button data-testid="start" @click="generation.start(9)">start</button>`,
});

it("navigates once the plan task exposes result.plan_id", async () => {
  vi.mocked(tasksApi.getTask).mockResolvedValue({
    ...task,
    status: "succeeded",
    result: { plan_id: 42 },
    progress: 1,
  });
  const wrapper = mountHost();
  await wrapper.get('[data-testid="start"]').trigger("click");
  await flushPromises();
  await vi.waitFor(() => expect(ready).toHaveBeenCalledWith(42));
});
```

`mountHost` 使用 `VueQueryPlugin` + `QueryClient`（retry 关闭），并 mock `@/api/tasks` 的 `getTask`。

- [ ] **Step 4: 运行确认失败并实现 `usePlanGeneration.ts`**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-generation.spec.ts`

Expected: FAIL。

实现要求：
- 用 `useQuery` 查询 `queryKeys.task(taskId)`，`enabled` 为 `taskId !== null`，运行中 `refetchInterval` 1.5s。
- `watch` 任务：`succeeded` → 取 `planIdForTask`，清空 `taskId`，非空时调用 `onReady`；`failed` / `canceled` / `interrupted` → 清空 `taskId`，不调用 `onReady`。
- `stop()` 清空 `taskId`。
- 注意：`onReady` 只调用一次；清空后查询禁用。

- [ ] **Step 5: 运行本任务测试**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-create-dialog.spec.ts tests/component/plan-generation.spec.ts`

Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/components/plans/PlanCreateDialog.vue frontend/src/composables/usePlanGeneration.ts frontend/tests/component/plan-create-dialog.spec.ts frontend/tests/component/plan-generation.spec.ts
git commit -m "feat(frontend): add plan creation flow" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: 路由、导航与计划列表页

**Files:**
- Modify: `frontend/src/router/index.ts`
- Modify: `frontend/src/navigation.ts`
- Modify: `frontend/src/components/shell/SidebarNav.vue`
- Create: `frontend/src/pages/PlansPage.vue`
- Test: `frontend/tests/unit/router-guards.spec.ts`
- Test: `frontend/tests/component/plans-page.spec.ts`
- Test: `frontend/tests/component/app-shell.spec.ts`

**Interfaces:**
- 路由：`/plans` name `plans`、`/plans/:id(\\d+)` name `planDetail`；`PlanDetailPage` 在 Task 7 创建前先用占位组件（`{ template: "<div />" }`）不现实，因为路由用动态 import。为避免 Task 6 依赖 Task 7，先在 Task 6 创建最小 `PlanDetailPage.vue`（仅 `<div class="page">{{ t("common.loading") }}</div>`），Task 7 替换。
- 导航：`navSections` 工作分组顺序为仪表盘、审核、执行计划、任务中心；`NavItem.badge` 增加 `"plans"`。
- `SidebarNav` 计划徽标 = 草稿总数 + 失败总数；失败 > 0 用 `danger`，否则 `info`；testid `plan-badge`。
- `PlansPage` 使用 Task 2 的 `parsePlanFilters` / `planFilterQuery`，Task 4 的 `PlanActionBar` 不用于列表；列表行使用 Task 2 的 `planActionAvailability` 自行派生快捷动作。

- [ ] **Step 1: 写路由与导航失败测试**

`tests/unit/router-guards.spec.ts` 增加：

```ts
it("registers the plan routes", async () => {
  const router = makeRouter();
  expect(router.resolve("/plans").name).toBe("plans");
  expect(router.resolve("/plans").meta.titleKey).toBe("nav.plans");
  expect(router.resolve("/plans/42").name).toBe("planDetail");
  expect(router.resolve("/plans/42").meta.titleKey).toBe("plan.detailTitle");
  await router.push("/plans/abc");
  expect(router.currentRoute.value.name).toBe("dashboard");
});
```

`tests/component/app-shell.spec.ts` 增加：
- mock `@/api/plans` 的 `listPlanSummaries`，默认返回空页。
- 路由表增加 `/plans`、`/plans/:id`。
- 断言导航文本包含「执行计划」；当 draft/failed 非零时 `[data-testid="plan-badge"]` 显示计数。

- [ ] **Step 2: 写 `PlansPage` 失败测试**

`tests/component/plans-page.spec.ts` 覆盖：

```ts
it("selects a library and loads its plans from the URL", async () => {
  const { wrapper } = await mountPage("/plans?library_id=3&status=draft&page=2&page_size=100");
  expect(plansApi.listPlanSummaries).toHaveBeenCalledWith(
    { library_id: 3, status: "draft", page: 2, page_size: 100 },
    expect.objectContaining({ signal: expect.any(AbortSignal) }),
  );
  expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(2);
});

it("defaults to the remembered library when no library is in the URL", async () => {
  localStorage.setItem("ms.review.lastLibrary", "3");
  const { router } = await mountPage("/plans");
  await flushPromises();
  expect(router.currentRoute.value.query.library_id).toBe("3");
});

it("shows the empty state and links to the library's generate entry", async () => {
  vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 50 });
  const { wrapper } = await mountPage("/plans?library_id=3");
  expect(wrapper.text()).toContain("还没有执行计划");
  expect(wrapper.get('[data-testid="plans-generate-link"]').attributes("href")).toBe("/libraries/3?plan=new");
});

it("executes a confirmed plan after confirmation and refreshes lists", async () => {
  const { wrapper } = await mountPage("/plans?library_id=3");
  await wrapper.get('[data-testid="plan-primary-42"]').trigger("click");
  expect(document.body.textContent).toContain("目标已存在则默认跳过");
  document.querySelector<HTMLButtonElement>('[data-testid="plan-list-execute-confirm"]')!.click();
  await flushPromises();
  expect(plansApi.executePlan).toHaveBeenCalledWith(42);
});

it("disables quick actions on a read-only library and shows the reason", async () => {
  vi.mocked(librariesApi.listLibraries).mockResolvedValue([{ ...library, effective_writable: false, read_only_reason: "驱动只读" }]);
  const { wrapper } = await mountPage("/plans?library_id=3");
  const button = wrapper.get('[data-testid="plan-primary-42"]');
  expect(button.attributes("disabled")).toBeDefined();
  expect(button.attributes("title")).toBe("驱动只读");
  expect(wrapper.find('[data-testid="plan-view-42"]').exists()).toBe(true);
});

it("shows the no-library state", async () => {
  vi.mocked(librariesApi.listLibraries).mockResolvedValue([]);
  const { wrapper } = await mountPage("/plans");
  expect(wrapper.text()).toContain("还没有媒体库");
  expect(wrapper.get('[data-testid="plans-new-library"]').attributes("href")).toBe("/libraries/new");
});

it("paginates and updates the URL", async () => {
  const { wrapper, router } = await mountPage("/plans?library_id=3&page=1&page_size=50");
  await wrapper.get('[data-testid="plan-next-page"]').trigger("click");
  await flushPromises();
  expect(router.currentRoute.value.query.page).toBe("2");
});
```

Fixture：3 条计划（confirmed、completed、draft），草稿无快捷动作。测试 `beforeEach` 需 mock `listLibraries` 返回可写库，并为 `executePlan` / `undoPlan` / `retryFailedPlanItems` 提供 `Task` fixture，避免 mutation 成功回调读取 `undefined`。`mountPage(path)` 挂载 `PlansPage`（`attachTo: document.body`），使用 QueryClient + pinia + router（`/plans`、`/plans/:id`、`/libraries/:id`、`/libraries/new`）。

- [ ] **Step 3: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/unit/router-guards.spec.ts tests/component/plans-page.spec.ts tests/component/app-shell.spec.ts`

Expected: FAIL。

- [ ] **Step 4: 实现路由与导航徽标**

`router/index.ts` 在 `review` 路由后加入：

```ts
{
  path: "plans",
  name: "plans",
  component: () => import("@/pages/PlansPage.vue"),
  meta: { titleKey: "nav.plans" },
},
{
  path: "plans/:id(\\d+)",
  name: "planDetail",
  component: () => import("@/pages/PlanDetailPage.vue"),
  meta: { titleKey: "plan.detailTitle" },
},
```

`navigation.ts` 导入 `ClipboardList`，在审核与任务之间加入：

```ts
{
  name: "plans",
  labelKey: "nav.plans",
  icon: ClipboardList,
  path: "/plans",
  matchNames: ["plans", "planDetail"],
  badge: "plans",
},
```

`SidebarNav.vue`：
- 增加 `draftPlansQuery` 与 `failedPlansQuery`（`listPlanSummaries({ status, page_size: 1 })`，`staleTime: 30_000`）。
- `planBadge`：总数 = 两者 total 之和；为 0 或都未加载时 null；tone 依据 failed > 0。
- 模板增加与任务徽标同结构的 `plan-badge`。

- [ ] **Step 5: 实现 `PlansPage.vue`**

结构：
- `<div class="page plans-page">`。
- 页头：`h1 plan.listTitle`、说明 `plan.listDescription`。
- 媒体库选择器（`data-testid="plans-library"`），选项来自 `listLibraries`；变化时 `router.push({ query: planFilterQuery(changePlanFilters(filters, { library_id })) })`。
- 状态筛选（`data-testid="plans-status"`）、页码大小（`data-testid="plans-page-size"`，50/100/200）。
- 数据查询：`useQuery({ queryKey: computed(() => queryKeys.plans(effectiveFilters)), queryFn: ({ signal }) => listPlanSummaries(effectiveFilters, { signal }), enabled: computed(() => filters.value.library_id !== undefined), placeholderData: keepPreviousData, staleTime: 10_000 })`。先让库解析的 `router.replace` 把 `library_id` 写入 URL，再发请求，避免一次无库范围的请求。
- 库解析：URL 中的 `library_id` 若存在于库列表则使用；否则在库加载完成后回退到 `readLastReviewLibrary()`（存在且有效）或第一个库，并用 `router.replace` 把 `library_id` 写入 URL；无库时显示 `plan.noLibrariesTitle` / `noLibrariesBody` + 新建库链接。
- 表格列：ID、类型（`plan.kind.*`）、模式（`planMode.*`）、状态（`StatusBadge`）、条目（`summary.items ?? —`）、创建时间（`RelativeTime`）、操作。
- 行 testid `plan-row-${id}`；查看按钮 `plan-view-${id}` → `router.push({ name: "planDetail", params: { id } })`。
- `readOnly = !library || !library.effective_writable`；`readOnlyReason = library?.read_only_reason ?? t("plan.readOnlyUnknown")`。库未加载时按只读处理，避免提前放开写入。
- 快捷动作：
  - `confirmed` → 执行；`partial` / `failed` → 重试；`completed` → 撤销；`draft` 与 undo 计划无快捷动作。
  - 可在 `library.effective_writable === false` 时**渲染为 disabled**，`title` 为 `read_only_reason`；`View` 始终可用。其他情况下点击打开确认弹窗（重试直接提交，无弹窗）。
  - 执行 / 撤销弹窗用 `ConfirmDialog`，testid 分别为 `plan-list-execute-confirm` / `plan-list-undo-confirm`；撤销 `danger`。点击确认时使用本地 `actionLocked` 锁，mutation settle 后释放，防止双击重复提交。
  - 成功后 toast（`plan.execute.started` / `plan.retry.started` / `plan.undo.started`），失效 `queryKeys.plansRoot` 与 `queryKeys.tasksRoot`；失败 `actionError` 使用 `translateError` 显示在 `role="alert"`。
- 空状态：无库时 `plan.noLibrariesTitle` / `noLibrariesBody` + 新建库链接 `data-testid="plans-new-library"` → `/libraries/new`；有库无计划时 `plan.emptyTitle` / `emptyBody`，并提供链接 `data-testid="plans-generate-link"` → `/libraries/${libraryId}?plan=new`；筛选状态无结果时 `plan.emptyFilteredBody`。
- 分页页脚：总数、页码、上一页 / 下一页 testid `plan-previous-page` / `plan-next-page`。
- 加载中显示骨架行；查询错误 `ErrorState` 可重试。
- 在 Task 6 同时创建最小 `PlanDetailPage.vue` 占位，Task 7 替换。

- [ ] **Step 6: 运行本任务测试**

Run: `cd frontend && pnpm exec vitest run tests/unit/router-guards.spec.ts tests/component/plans-page.spec.ts tests/component/app-shell.spec.ts`

Expected: PASS。

- [ ] **Step 7: 提交**

```bash
git add frontend/src/router/index.ts frontend/src/navigation.ts frontend/src/components/shell/SidebarNav.vue frontend/src/pages/PlansPage.vue frontend/src/pages/PlanDetailPage.vue frontend/tests/unit/router-guards.spec.ts frontend/tests/component/plans-page.spec.ts frontend/tests/component/app-shell.spec.ts
git commit -m "feat(frontend): add plans list and navigation" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7: 计划详情页骨架

**Files:**
- Modify: `frontend/src/pages/PlanDetailPage.vue`（替换占位）
- Test: `frontend/tests/component/plan-detail-page.spec.ts`

**Interfaces:**
- 路由参数 `id`；查询 `getPlan`；计划加载后再用 `plan.library_id` 查询 `getLibrary`。
- 复用 Task 3 的 `PlanSummaryBar`、`PlanLedger`；Task 4 的 `PlanActionBar`（本任务只渲染，动作在 Task 8 接线）。
- 根 `data-testid="plan-detail"`；页头 testid：`plan-title`、`plan-status`、`plan-result`；返回链接 `plan-back`。

- [ ] **Step 1: 写骨架失败测试**

测试文件 mock：`@/api/plans`（`getPlan`、`confirmPlan`、`executePlan`、`undoPlan`、`retryFailedPlanItems`）、`@/api/libraries`（`getLibrary`）、`@/api/tasks`（`listTasks`、`getTask`、`cancelTask`）。`mountPage(path)` 使用 `attachTo: document.body`，路由至少包含 `/plans/:id`、`/plans`、`/libraries/:id`。

```ts
it("loads a plan, renders header, summary and ledger", async () => {
  const { wrapper } = await mountPage("/plans/42");
  expect(wrapper.get('[data-testid="plan-title"]').text()).toContain("执行计划 #42");
  expect(wrapper.get('[data-testid="plan-status"]').text()).toContain("草稿");
  expect(wrapper.get('[data-testid="plan-summary"]').text()).toContain("条目 3");
  expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(3);
});

it("shows the read-only banner and disabled write actions", async () => {
  vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "confirmed" });
  vi.mocked(librariesApi.getLibrary).mockResolvedValue({ ...library, effective_writable: false, read_only_reason: "驱动只读" });
  const { wrapper } = await mountPage("/plans/42");
  expect(wrapper.text()).toContain("只读媒体库");
  expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled")).toBeDefined();
  expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("title")).toContain("驱动只读");
});

it("renders an undo plan with a link to the original plan", async () => {
  vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, kind: "undo", status: "undone", undo_of_plan_id: 41 });
  const { wrapper } = await mountPage("/plans/43");
  expect(wrapper.get('[data-testid="plan-title"]').text()).toContain("撤销记录 #43");
  expect(wrapper.get('[data-testid="plan-original-link"]').attributes("href")).toBe("/plans/41");
  expect(wrapper.find('[data-testid="plan-action-undo"]').exists()).toBe(false);
});

it("shows the result summary for executed plans", async () => {
  vi.mocked(plansApi.getPlan).mockResolvedValue({
    ...plan,
    status: "partial",
    items: [
      { ...plan.items[0], status: "succeeded" },
      { ...plan.items[1], status: "failed" },
      { ...plan.items[2], status: "skipped" },
    ],
  });
  const { wrapper } = await mountPage("/plans/42");
  expect(wrapper.get('[data-testid="plan-result"]').text()).toContain("成功 1");
  expect(wrapper.get('[data-testid="plan-result"]').text()).toContain("失败 1");
  expect(wrapper.get('[data-testid="plan-result"]').text()).toContain("跳过 1");
});

it("disables writes when the library status cannot be read", async () => {
  vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "confirmed" });
  vi.mocked(librariesApi.getLibrary).mockRejectedValue(new AppError(40401, "媒体库不存在", 404));
  const { wrapper } = await mountPage("/plans/42");
  expect(wrapper.text()).toContain("无法读取媒体库状态");
  expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled")).toBeDefined();
});

it("shows an error state with retry", async () => {
  vi.mocked(plansApi.getPlan).mockRejectedValue(new AppError(40401, "执行计划不存在", 404));
  const { wrapper } = await mountPage("/plans/42");
  expect(wrapper.text()).toContain("执行计划不存在");
  expect(wrapper.find(".error-state__retry").exists()).toBe(true);
});
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-detail-page.spec.ts`

Expected: FAIL。

- [ ] **Step 3: 实现骨架**

要求：
- `planQuery`：`queryKey: queryKeys.plan(id)`、`queryFn: getPlan`、`staleTime: 10_000`、`retry: 1`。
- `libraryQuery`：`enabled` 当 `plan` 存在；`queryKey: queryKeys.library(plan.library_id)`、`queryFn: getLibrary`、`staleTime: 60_000`。
- 页头：
  - 返回链接 `/plans?library_id=${plan.library_id}`，testid `plan-back`。
  - 标题：apply → `plan.detailTitle #id`；undo → `plan.kind.undo #id`。
  - `StatusBadge data-testid="plan-status"`。
  - 元信息：模式、条目数、创建时间；undo 计划显示「撤销计划 #Y」链接 testid `plan-original-link`。
- 只读：`library.effective_writable === false` 时显示 `Banner tone="warning"`（`ReadOnlyBadge` + 原因），并把 `readOnly=true` 传给 `PlanActionBar`。`readOnlyReason = library.read_only_reason ?? t("plan.readOnlyUnknown")`；库查询失败时显示 `plan.libraryError` 且 `writableKnown=false`。
- `PlanActionBar` 渲染；本任务不接事件（Task 8）。
- 结果摘要：状态为 `completed` / `partial` / `failed` 时，用 `planItemCounts` 渲染 `plan.result` 到 `plan-result`。
- `PlanSummaryBar`、`PlanLedger`。
- 加载骨架 / `ErrorState`（现有重试按钮类名为 `.error-state__retry`，没有 testid；测试用该类名断言）。

- [ ] **Step 4: 运行本任务测试**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-detail-page.spec.ts`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/pages/PlanDetailPage.vue frontend/tests/component/plan-detail-page.spec.ts
git commit -m "feat(frontend): add plan detail ledger page" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 8: 计划详情动作、进度与取消

**Files:**
- Modify: `frontend/src/pages/PlanDetailPage.vue`
- Test: `frontend/tests/component/plan-detail-page.spec.ts`

**Interfaces:**
- 使用 `confirmPlan`、`executePlan`、`undoPlan`、`retryFailedPlanItems`、`cancelTask`、`listTasks`、`getTask`。
- 使用 Task 4 的 `ConfirmArm`、`PlanTaskStrip`、`TaskDrawer`。
- 新增 testid：`plan-execute-confirm`、`plan-undo-confirm`、`plan-cancel-confirm`。

- [ ] **Step 1: 写确认 / 执行 / 撤销 / 重试失败测试**

```ts
it("arms, requires the checkbox and confirms the plan", async () => {
  vi.mocked(plansApi.confirmPlan).mockResolvedValue({ ...plan, status: "confirmed" });
  const { wrapper } = await mountPage("/plans/42");
  await wrapper.get('[data-testid="plan-action-confirm"]').trigger("click");
  expect(wrapper.get('[data-testid="confirm-arm"]').exists()).toBe(true);
  expect(wrapper.get('[data-testid="confirm-arm-submit"]').attributes("disabled")).toBeDefined();
  await wrapper.get('[data-testid="confirm-arm-checkbox"]').setValue(true);
  await wrapper.get('[data-testid="confirm-arm-submit"]').trigger("click");
  await flushPromises();
  expect(plansApi.confirmPlan).toHaveBeenCalledWith(42);
  expect(wrapper.get('[data-testid="plan-status"]').text()).toContain("已确认");
});

it("executes after confirmation and tracks the returned task", async () => {
  vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "confirmed" });
  vi.mocked(plansApi.executePlan).mockResolvedValue(executeTask);
  vi.mocked(tasksApi.getTask).mockResolvedValue(executeTask);
  const { wrapper } = await mountPage("/plans/42");
  await wrapper.get('[data-testid="plan-action-execute"]').trigger("click");
  expect(document.body.textContent).toContain("目标已存在则默认跳过");
  document.querySelector<HTMLButtonElement>('[data-testid="plan-execute-confirm"]')!.click();
  await flushPromises();
  expect(plansApi.executePlan).toHaveBeenCalledWith(42);
  expect(tasksApi.getTask).toHaveBeenCalledWith(9);
});

it("retries failed items", async () => {
  vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "partial" });
  vi.mocked(plansApi.retryFailedPlanItems).mockResolvedValue({ ...executeTask, id: 10 });
  const { wrapper } = await mountPage("/plans/42");
  await wrapper.get('[data-testid="plan-action-retry"]').trigger("click");
  await flushPromises();
  expect(plansApi.retryFailedPlanItems).toHaveBeenCalledWith(42);
});

it("undoes a completed plan after confirmation", async () => {
  vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "completed" });
  vi.mocked(plansApi.undoPlan).mockResolvedValue({ ...executeTask, id: 11, type: "undo" });
  const { wrapper } = await mountPage("/plans/42");
  await wrapper.get('[data-testid="plan-action-undo"]').trigger("click");
  document.querySelector<HTMLButtonElement>('[data-testid="plan-undo-confirm"]')!.click();
  await flushPromises();
  expect(plansApi.undoPlan).toHaveBeenCalledWith(42);
});

it("does not call confirm twice while the mutation is pending", async () => {
  let resolve!: (value: PlanDetail) => void;
  vi.mocked(plansApi.confirmPlan).mockReturnValue(new Promise((r) => (resolve = r)));
  const { wrapper } = await mountPage("/plans/42");
  await wrapper.get('[data-testid="plan-action-confirm"]').trigger("click");
  await wrapper.get('[data-testid="confirm-arm-checkbox"]').setValue(true);
  await wrapper.get('[data-testid="confirm-arm-submit"]').trigger("click");
  await wrapper.get('[data-testid="confirm-arm-submit"]').trigger("click");
  expect(plansApi.confirmPlan).toHaveBeenCalledTimes(1);
  resolve({ ...plan, status: "confirmed" });
  await flushPromises();
});
```

注：执行 / 撤销 / 取消弹窗由 Reka UI Portal 渲染到 `document.body`，命中按钮必须用 `document.querySelector`，不要用 `wrapper.get`。

- [ ] **Step 2: 写执行中进度、取消与任务深链测试**

```ts
it("shows progress for an executing plan and cancels its task", async () => {
  vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "executing" });
  vi.mocked(tasksApi.listTasks).mockResolvedValue({ items: [{ ...executeTask, plan_id: 42 }], total: 1, page: 1, page_size: 50 });
  vi.mocked(tasksApi.cancelTask).mockResolvedValue({ ...executeTask, cancel_requested: true });
  const { wrapper } = await mountPage("/plans/42");
  expect(wrapper.get('[data-testid="plan-task-strip"]').exists()).toBe(true);
  await wrapper.get('[data-testid="plan-task-cancel"]').trigger("click");
  document.querySelector<HTMLButtonElement>('[data-testid="plan-cancel-confirm"]')!.click();
  await flushPromises();
  expect(tasksApi.cancelTask).toHaveBeenCalledWith(9);
});

it("opens the task drawer from the plan task strip", async () => {
  vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "executing" });
  vi.mocked(tasksApi.listTasks).mockResolvedValue({ items: [{ ...executeTask, plan_id: 42 }], total: 1, page: 1, page_size: 50 });
  vi.mocked(tasksApi.getTask).mockResolvedValue(executeTask);
  const { wrapper } = await mountPage("/plans/42");
  await wrapper.get('[data-testid="plan-task-view"]').trigger("click");
  await flushPromises();
  expect(tasksApi.getTask).toHaveBeenCalledWith(9);
});
```

- [ ] **Step 3: 运行确认失败**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-detail-page.spec.ts`

Expected: FAIL，动作未接线。

- [ ] **Step 4: 实现动作与进度**

要求：
- mutation：
  - `confirmMutation`：`confirmPlan(id)`；成功用响应 `setQueryData(queryKeys.plan(id), updated)`，失效 `plansRoot`，toast `plan.confirm.done`，关闭 ConfirmArm。
  - `executeMutation`：`executePlan(id)`；成功设置 `trackedTaskId = task.id`，失效 `planRoot` / `plansRoot` / `tasksRoot`，toast `plan.execute.started`，关闭弹窗。
  - `retryMutation`：`retryFailedPlanItems(id)`；同上，toast `plan.retry.started`。
  - `undoMutation`：`undoPlan(id)`；同上，toast `plan.undo.started`。
  - `cancelMutation`：`cancelTask(task.id)`；成功失效 `task` / `tasksRoot`，toast `plan.cancel.started`，关闭弹窗。
- 所有 mutation `onError` 用 `translateError` 写入 `actionError`，模板 `role="alert"`。
- 所有动作入口（确认臂、执行 / 撤销 / 取消弹窗、重试按钮）使用本地 `actionLocked` 布尔锁：点击即置 true，mutation `onSettled` 释放。不要只依赖 `isPending`，它在下一个渲染周期才更新，同 tick 双击会重复提交。
- 确认臂：`armOpen` 由确认按钮打开；`ConfirmArm` 的 `confirm` 调用 `confirmMutation.mutate()`，`cancel` 关闭。
- 执行 / 撤销使用 `ConfirmDialog`，标题 / 描述 / 确认按钮文案来自 `plan.execute.*` / `plan.undo.*`；`confirmTestId` 分别为 `plan-execute-confirm` / `plan-undo-confirm`。只读时按钮 disabled，不会打开。
- 任务查询：
  - `trackedTaskId` + `useQuery(queryKeys.task(id), getTask)`，运行中 2s 轮询。
  - 计划状态为 `executing` / `undoing` 时，额外用 `listTasks({ type, library_id, page_size: 50 })` 查找 `plan_id === plan.id` 且状态 `pending` / `running` 的任务（用于刷新后恢复）。类型：`undoing` → `undo`；`executing` 且 `kind === "undo"` → `undo`，否则 `execute`。禁用时使用 `["plan-active-task", "none"]` 作为占位 query key，不要用 `undefined` 构造 `queryKeys.tasks`。
  - `displayTask = trackedTask ?? matchedTask`。
  - 计划状态为 `executing` / `undoing` 时渲染 `PlanTaskStrip`（canCancel = 任务状态 pending/running）。
  - `view` 打开 `TaskDrawer`；`cancel` 打开 `ConfirmDialog`（`plan.cancel.*`），确认调用 `cancelMutation`。
- 动作成功后不要本地伪造条目状态；依赖 `plan.progress` / `plan.finished` SSE 失效 `planRoot` 与任务完成失效。
- 进度条使用执行任务的真实 `task.progress` / `counts`（后端同时发 `plan.progress`，现有 `useTaskEvents` 已失效 `planRoot` 与 `plansRoot`）；不要用定时器伪造计划进度。
- `busy` = 任一 mutation `isPending`，传给 `PlanActionBar` / `ConfirmArm` / `PlanTaskStrip`。

- [ ] **Step 5: 运行本任务测试**

Run: `cd frontend && pnpm exec vitest run tests/component/plan-detail-page.spec.ts`

Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/pages/PlanDetailPage.vue frontend/tests/component/plan-detail-page.spec.ts
git commit -m "feat(frontend): wire plan confirm execute and undo" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 9: 生成入口与计划深链

**Files:**
- Modify: `frontend/src/pages/LibraryDetailPage.vue`
- Modify: `frontend/src/components/media/SeriesDetailPanel.vue`
- Modify: `frontend/src/pages/ReviewPage.vue`
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/src/pages/TasksPage.vue`
- Modify: `frontend/src/components/tasks/TaskDrawer.vue`
- Test: `frontend/tests/component/library-detail-page.spec.ts`
- Test: `frontend/tests/component/series-detail-panel.spec.ts`
- Test: `frontend/tests/component/review-page.spec.ts`
- Test: `frontend/tests/component/dashboard-page.spec.ts`
- Test: `frontend/tests/component/tasks-page.spec.ts`
- Test: `frontend/tests/component/task-drawer.spec.ts`

**Interfaces:**
- `LibraryDetailPage`：
  - 新增 `library-generate-plan` 按钮与 `library-all-plans` 链接（href `/plans?library_id=${id}`）。
  - 使用 Task 5 的 `PlanCreateDialog` 与 `usePlanGeneration`；生成任务成功后 `router.push({ name: "planDetail", params: { id } })`。
  - `?plan=new` 打开对话框并从 URL 移除该参数。
- `SeriesDetailPanel` emits `generatePlan: []`；按钮 `detail-generate-plan`。
- `ReviewPage` 处理 `generatePlan` → `router.push({ name: "libraryDetail", params: { id: libraryId }, query: { plan: "new" } })`。
- `DashboardPage` 草稿计划行按钮改名为「查看计划」，跳转 `planDetail`，testid `dashboard-plan-${id}`。
- `TasksPage` 行内 `planIdForTask(task)` 非空时显示「查看计划」按钮，testid `task-plan-${id}`。
- `TaskDrawer` 在任务详情中显示「查看计划」链接，testid `task-drawer-plan`。

- [ ] **Step 1: 写入口失败测试**

`library-detail-page.spec.ts` 增加（`mountPage` 改为接受 `path = "/libraries/10"`；路由增加 `/plans/:id` name `planDetail`；`@/api/tasks` mock 增加 `getTask`；`@/api/plans` mock 增加 `createPlan`）：

```ts
it("offers generate and all-plans entries in the recent plans section", async () => {
  const { wrapper } = await mountPage();
  expect(wrapper.get('[data-testid="library-generate-plan"]').exists()).toBe(true);
  expect(wrapper.get('[data-testid="library-all-plans"]').attributes("href")).toBe("/plans?library_id=10");
});

it("opens the generate dialog from ?plan=new", async () => {
  await mountPage("/libraries/10?plan=new");
  expect(document.querySelector('[data-testid="plan-create-form"]')).not.toBeNull();
});

it("starts generation and navigates to the new plan when the task exposes result.plan_id", async () => {
  vi.mocked(plansApi.createPlan).mockResolvedValue(planTask);
  vi.mocked(tasksApi.getTask).mockResolvedValue({ ...planTask, status: "succeeded", result: { plan_id: 42 } });
  const { wrapper, router } = await mountPage();
  await wrapper.get('[data-testid="library-generate-plan"]').trigger("click");
  const form = document.querySelector<HTMLFormElement>('[data-testid="plan-create-form"]')!;
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await flushPromises();
  await vi.waitFor(() => expect(router.currentRoute.value.name).toBe("planDetail"));
});
```

注：Drawer 由 Portal 渲染，`plan-create-form` 必须用 `document.querySelector` 查询。`planTask` 是 `Task` fixture（`type: "plan"`、`status: "pending"`、`plan_id: null`、`result: null`）。

`series-detail-panel.spec.ts`：点击 `detail-generate-plan`，断言 `wrapper.emitted("generatePlan")`。

`review-page.spec.ts`：先点击第一部剧集进入详情，再点击 `detail-generate-plan`，断言 `router.currentRoute.value.fullPath === "/libraries/3?plan=new"`。

`dashboard-page.spec.ts`：草稿计划行按钮文案「查看计划」，点击后 `router.currentRoute.value.fullPath === "/plans/42"`；测试路由增加 `/plans/:id`。

`tasks-page.spec.ts`：为 plan 任务 fixture 增加 `plan_id`，断言 `task-plan-7` 存在并跳转 `/plans/4`；测试路由增加 `/plans/:id`。

`task-drawer.spec.ts`：任务 `plan_id: 4` 时抽屉显示「查看计划」链接 `/plans/4`。

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && pnpm exec vitest run tests/component/library-detail-page.spec.ts tests/component/series-detail-panel.spec.ts tests/component/review-page.spec.ts tests/component/dashboard-page.spec.ts tests/component/tasks-page.spec.ts tests/component/task-drawer.spec.ts`

Expected: FAIL。

- [ ] **Step 3: 实现入口**

`LibraryDetailPage.vue`：
- 在「最近计划」区标题右侧放 `AppButton data-testid="library-generate-plan"`（`library.generatePlan`）与 `RouterLink data-testid="library-all-plans"`（`library.allPlans`）。
- `planOpen` ref；`PlanCreateDialog` 放在页面弹层区。
- `const planGeneration = usePlanGeneration({ onReady: (id) => void router.push({ name: "planDetail", params: { id } }) })`。
- `onPlanStarted(task)`：关闭对话框，`planGeneration.start(task.id)`，失效 `tasksRoot` / `plansRoot`。
- `watch(() => route.query.plan, (value) => { if (value === "new") { planOpen.value = true; const query = { ...route.query }; delete query.plan; void router.replace({ query }); } }, { immediate: true })`。

`SeriesDetailPanel.vue`：emit 类型增加 `generatePlan: []`；在操作区增加 `AppButton data-testid="detail-generate-plan"`，文案 `review.generatePlan`，点击 emit。

`ReviewPage.vue`：`<SeriesDetailPanel ... @generate-plan="goGeneratePlan" />`；`goGeneratePlan` 执行上述 push。

`DashboardPage.vue`：
- 类型改用 `PlanSummary`；新增 `viewPlan(id)`。
- 草稿计划行按钮 `data-testid="dashboard-plan-${row.plan.id}"`，文案 `dashboard.viewPlan`，点击 `viewPlan`。
- 不再使用 `viewLibrary` 处理计划行；`viewLibrary` 仍可保留给其他用途，若未使用则删除以免 lint 报错。

`TasksPage.vue`：行操作中当 `planIdForTask(task)` 非空时渲染 `AppButton data-testid="task-plan-${task.id}"`，点击 push `planDetail`。

`TaskDrawer.vue`：`const planId = computed(() => (task.value ? planIdForTask(task.value) : null))`；在详情区渲染 `RouterLink data-testid="task-drawer-plan"` 到 `/plans/${planId}`。

- [ ] **Step 4: 运行入口测试**

Run: `cd frontend && pnpm exec vitest run tests/component/library-detail-page.spec.ts tests/component/series-detail-panel.spec.ts tests/component/review-page.spec.ts tests/component/dashboard-page.spec.ts tests/component/tasks-page.spec.ts tests/component/task-drawer.spec.ts`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/pages/LibraryDetailPage.vue frontend/src/components/media/SeriesDetailPanel.vue frontend/src/pages/ReviewPage.vue frontend/src/pages/DashboardPage.vue frontend/src/pages/TasksPage.vue frontend/src/components/tasks/TaskDrawer.vue frontend/tests/component/library-detail-page.spec.ts frontend/tests/component/series-detail-panel.spec.ts frontend/tests/component/review-page.spec.ts frontend/tests/component/dashboard-page.spec.ts frontend/tests/component/tasks-page.spec.ts frontend/tests/component/task-drawer.spec.ts
git commit -m "feat(frontend): add plan entry points" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 10: E2E、README 与阶段门禁

**Files:**
- Modify: `frontend/tests/e2e/assets.spec.ts`
- Modify: `frontend/README.md`

**Interfaces:**
- 复用 Task 6–9 的 testid：`library-generate-plan`、`plan-mode`、`plan-create-submit`、`plan-status`、`plan-summary`、`plan-row-*`、`plan-action-confirm`、`confirm-arm-checkbox`、`confirm-arm-submit`、`plan-action-execute`、`plan-execute-confirm`、`plan-result`、`plan-action-undo`、`plan-undo-confirm`、`plan-ledger`。

- [ ] **Step 1: 扩展 E2E**

在 `assets.spec.ts` 的现有 9b（审核）之后、10（SSE 断线）之前插入 9c：

```ts
// 9c. Plan loop: generate → confirm → execute → undo.
await page.goto("/tasks?type=scrape&page_size=50");
const scrapeRows = page.locator('[data-testid^="task-row-"]').filter({ hasText: "刮削" });
await expect(scrapeRows.first()).toBeVisible();
await expect(scrapeRows.filter({ hasText: "已完成" })).toHaveCount(3, { timeout: 30_000 });

const libraryId = new URL(reviewUrl).pathname.split("/")[2];
await page.goto(`/libraries/${libraryId}`);
await page.getByTestId("library-generate-plan").click();
const planDialog = page.getByRole("dialog");
await expect(planDialog.getByText("只生成计划，不写文件")).toBeVisible();
await planDialog.getByTestId("plan-mode").getByText("整理归档").click();
await planDialog.getByTestId("plan-create-submit").click();
await page.waitForURL(/\/plans\/\d+$/, { timeout: 30_000 });
const planUrl = page.url();
await expect(page.getByTestId("plan-status")).toContainText("草稿");
await expect(page.getByTestId("plan-summary")).toContainText("条目 3");
await expect(page.locator('[data-testid^="plan-row-"]')).toHaveCount(3);

await page.getByTestId("plan-action-confirm").click();
await expect(page.getByTestId("confirm-arm")).toBeVisible();
await expect(page.getByTestId("confirm-arm-submit")).toBeDisabled();
await page.getByTestId("confirm-arm-checkbox").check();
await page.getByTestId("confirm-arm-submit").click();
await expect(page.getByTestId("plan-status")).toContainText("已确认");

await page.getByTestId("plan-action-execute").click();
const executeDialog = page.getByRole("alertdialog");
await expect(executeDialog).toContainText("目标已存在则默认跳过");
await page.getByTestId("plan-execute-confirm").click();
await expect(page.getByTestId("plan-status")).toContainText("已完成", { timeout: 30_000 });
await expect(page.getByTestId("plan-result")).toContainText("成功 3");

await page.getByTestId("plan-action-undo").click();
const undoDialog = page.getByRole("alertdialog");
await expect(undoDialog).toContainText("只删除本工具新建的 NFO");
await page.getByTestId("plan-undo-confirm").click();
await expect(page.getByTestId("plan-status")).toContainText("已撤销", { timeout: 30_000 });
await expect(page.locator('[data-testid^="plan-row-"]').first()).toContainText("已撤销");
```

在现有 12（移动端审核）之后追加：

```ts
// 13. Mobile plan ledger fits 375px and keeps the before/after labels.
await page.goto(planUrl);
expect(
  await page.evaluate(
    () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
  ),
).toBe(true);
await expect(page.getByTestId("plan-ledger")).toBeVisible();
await expect(page.getByTestId("plan-ledger")).toContainText("执行前");
await expect(page.getByTestId("plan-ledger")).toContainText("执行后");
```

- [ ] **Step 2: 更新 README**

- 标题改为「前端（阶段 4）」。
- 开发说明加入 `/plans` 与 `/plans/:id`：生成 → 确认 → 执行 → 撤销、失败条目重试、只读禁用。
- E2E 说明加入阶段 4 闭环与 375px 账本。
- 「阶段 0–3 范围」改为「阶段 0–4 范围」，加入阶段 4 段落。
- 「后续阶段」只剩阶段 5：设置页、缓存清理、健康检查、axe 全量扫描、视觉基线、命令面板（⌘K）与移动端底部工作栏重构。

- [ ] **Step 3: 运行完整门禁**

Run:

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

Expected: 全部退出码 0；覆盖率达标；入口 gzip < 250KB；E2E 全绿。若 `format:check` 失败，先运行 `pnpm format` 再复跑；不要手工绕过 lint / 格式化。

- [ ] **Step 4: 提交**

```bash
git add frontend/tests/e2e/assets.spec.ts frontend/README.md
git commit -m "test(frontend): add stage 4 e2e and docs" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## 完成定义

- `/plans` 在库上下文内列出计划，支持媒体库、状态、分页（50/100/200）筛选，筛选与当前库写入 URL，刷新 / 后退可恢复；无 URL 库时使用上次审核库或第一个库。
- `/plans/:id` 展示计划头、摘要、BEFORE / AFTER 账本；账本支持状态 / 动作 / 剧集筛选与「显示 X / Y」；失败行错误始终可见。
- 草稿确认必须展开 ConfirmArm 并勾选「我已逐条查看变更」；确认后执行按钮出现；执行后状态与条目状态来自重新拉取的计划。
- 执行、失败条目重试、撤销都调用真实接口；执行 / 撤销前后有明确确认文案；撤销说明只删除本工具创建的 NFO / 图片 / 空目录。
- 执行中显示真实任务进度；可查看任务；运行中可请求取消，文案说明取消在当前条目完成后生效。
- 只读媒体库：确认可用；执行、重试、撤销禁用并显示 `read_only_reason` 或「无法确认媒体库写入能力」。
- 库详情有「生成执行计划」与「查看全部计划」；审核详情有「去生成执行计划」；仪表盘草稿计划行与任务中心「查看计划」可达。
- 生成任务成功后自动跳转新计划；失败不跳转，用户可从任务中心查看原因。
- 导航「执行计划」显示草稿 + 失败计数；失败优先红色。
- 不显示计划编辑、删除、撤销预览、冲突数或批量计划入口。
- E2E 覆盖生成 → 确认 → 执行 → 撤销与 375px 账本；README 与质量门禁更新。

## 后续计划（本计划不实现）

- 阶段 5：设置页、缓存清理、健康检查、axe 全量扫描、视觉基线、命令面板（⌘K）、移动端底部工作栏重构、媒体库详情标签页重构（含「剧集」标签页）。
- 后端 P2：目录浏览、完整日志归档、跨库审核队列、剧集级计划、批量刮削 / 批量匹配。
