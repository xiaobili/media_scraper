# 前端阶段 2：扫描与任务 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付阶段 2 的“扫描与任务”闭环：媒体库扫描入口、任务中心（筛选 / 分页 / 取消 / 重试 / 详情与操作记录）、SSE 实时进度与断线轮询回退、全局活动条与导航任务计数，以及只展示真实能力的仪表盘工作队列与媒体库书架。

**Architecture:** 在已完成的阶段 1 上继续使用 Vue Router、TanStack Query、Pinia 与 openapi-fetch。任务数据全部走 Query：SSE 事件只更新/失效 Query 缓存，Pinia 仅保存 SSE 连接状态与当前会话跟踪的任务 ID。EventSource 断线或 15 秒无 heartbeat 时进入离线态并启动 5 秒轮询；恢复后停止轮询。扫描入口、任务详情抽屉、活动条与仪表盘共享同一套任务 schema、过滤器和展示组件。

**Tech Stack:** 阶段 0–1 的 Vue 3.5.46 / Vue Router 5.5.1 / Pinia 4.1.0 / @tanstack/vue-query 5.108.4 / openapi-fetch 0.17.0 / vue-i18n 11.4.23 / Zod 4.6.7 / Reka UI 2.11.0 / Lucide / Vite 8.3.8 / TypeScript 5.9.3 / Vitest 5.1.1 / Playwright 1.65.1。阶段 2 不新增依赖。

**Spec:** [`docs/frontend-design.md`](../../frontend-design.md) v1.0（已批准，§13 D1–D8）；本计划只覆盖 §11 的**阶段 2**，页面事实来自 §3.2、§5.2、§5.3、§5.6、§5.10、§7.4–§7.8 与 §8.2。

---

## 全局约束

- 同源部署；`credentials: "same-origin"`；CSRF Token 只在内存，写请求由阶段 0 的客户端中间件注入。
- SSE 使用浏览器原生 `EventSource("/api/v1/events", { withCredentials: true })`，不自己实现带自定义头的 SSE；断线由浏览器自动重连。
- 所有服务端数据用 TanStack Query；SSE 事件不得直接改写 Pinia 列表，只更新 Query 缓存或使其失效。
- 所有用户可见文案走 `vue-i18n` 的 `zh-CN` key；术语按 GLOSSARY：扫描、任务、操作记录、媒体库、媒体源端点。后端返回的 `message` / `error_message` 作为数据原样展示，不翻译。
- 时间用 `Intl.DateTimeFormat("zh-CN")`；相对时间复用 `RelativeTime`；数字用 `formatCount`；耗时用 `duration.*` key。
- 任务完成后的失效范围按 §7.5：`scan` → libraries / library / tasks；`match`、`scrape` → series / tasks；`plan` → plans / tasks；`execute`、`undo` → plan / plans / tasks；延迟 600ms 再失效。
- 任务动作可用性：取消仅 `pending` / `running`；重试仅 `failed` / `canceled` / `interrupted` / `partial`；计划删除与执行入口属于阶段 4，本阶段不提供。
- 只读媒体库仍可扫描；扫描不写媒体文件。阶段 2 不提供执行 / 撤销入口，不伪造后端能力。
- 任务筛选状态写入 URL：`status`、`type`、`library_id`、`page`、`page_size`；刷新与浏览器后退必须恢复。页面状态不在 Pinia 复制。
- SSE 断线 / 15 秒无事件：活动条显示“离线，正在重连”，启动 5 秒轮询；`document.hidden` 时暂停轮询；恢复后停止轮询。
- 表单与按钮沿用阶段 0–1 的 token 与组件；不使用大圆角卡片、渐变、投影。进度条使用 `role="progressbar"` 与 `aria-valuenow/min/max`；状态不能只靠颜色。
- 测试：Vitest + Vue Test Utils 覆盖单元/组件；Playwright 扩展阶段 1 的 E2E；覆盖率沿用阶段 0 阈值（整体 ≥ 80%，行/函数 ≥ 80%，分支 ≥ 70%）。
- 入口 JS gzip < 250KB；任务中心与仪表盘继续路由级代码分割。

## Review Focus

以下五类是 spec 暗示、但最容易在阶段 2 做错或漏测的输入；每条都在对应任务的测试里钉住。

1. **SSE 断线与心跳超时**：EventSource `error` 或 15 秒无 heartbeat 时活动条必须显示离线、启动 5 秒轮询；恢复后停止轮询；`document.hidden` 时暂停轮询。测试在 Task 4 与 Task 10。
2. **任务结束后的失效范围**：`task.finished` 必须按任务类型失效正确 Query（尤其 `execute` / `undo` 还要失效计划），并在 600ms 后执行，不能只刷新任务列表。测试在 Task 2 与 Task 4。
3. **筛选 / 分页与 URL**：刷新 `/tasks?status=failed&type=scan&library_id=3&page=2&page_size=100` 必须恢复同一查询；非法值回退默认；改筛选重置页码。测试在 Task 6。
4. **动作可用性与只读边界**：扫描允许用于只读媒体库；取消只对 `pending` / `running` 出现，重试只对 `failed` / `canceled` / `interrupted` / `partial` 出现；任务已结束时点击取消不能发出请求。测试在 Task 2、Task 6 与 Task 8。
5. **缺失字段与空数据**：后端 `counts` / `params` / `result` 可能为 `{}` / `null`，任务列表与详情不能崩溃或显示伪造数字；无媒体库、无任务、无操作记录各有诚实空状态。测试在 Task 1、Task 5、Task 6 与 Task 8。

## 阶段 2 切片（实现调用）

- **包含**：任务 schema / API / Query keys；任务展示与动作规则；SSE 客户端与活动状态 Store；事件流 composable 与轮询回退；任务进度条与任务详情抽屉；`/tasks` 任务中心（筛选、分页、取消、重试、操作记录）；媒体库详情的扫描入口；真实仪表盘（工作队列 + 媒体库书架 + 扫描）；全局活动条与导航任务计数；E2E 与质量门禁。
- **不包含**：审核工作台（阶段 3）、执行计划列表 / 账本 / 确认 / 执行 / 撤销（阶段 4）、设置页与 axe / 视觉基线（阶段 5）；不提供批量取消 / 批量重试（后端无对应接口）；不新增命令面板（⌘K）与移动端底部工作栏重构，这两项留到后续阶段。
- **仪表盘诚实降级**：待审核数量来自 `LibraryOut.stats.review_pending`，本阶段只提供“查看媒体库”入口，不提供“去审核”假按钮；草稿计划同样只链接到媒体库详情，计划详情在阶段 4 提供。媒体库书架只显示“开始扫描”和“查看媒体库”，不显示审核 / 生成计划按钮。
- **任务中心诚实降级**：执行 / 撤销计划任务可以查看详情与操作记录，但“查看计划”入口在阶段 4 加入；本阶段不显示该按钮。
- **SSE 范围**：只处理 `task.progress`、`task.finished`、`plan.progress`、`plan.finished`、`resync`、`heartbeat`；不依赖不存在的 `task.created`。

## 文件结构

```text
frontend/
├── src/
│   ├── api/
│   │   ├── events.ts                 # EventSource 封装与事件解析
│   │   ├── plans.ts                  # 扩展 PlanFilters
│   │   ├── query-keys.ts             # 任务/计划列表与详情 key
│   │   └── tasks.ts                  # 任务 CRUD、扫描、日志
│   ├── composables/
│   │   ├── useTaskActivity.ts        # 运行中/失败计数与当前任务
│   │   └── useTaskEvents.ts          # SSE + 轮询回退 + Query 失效
│   ├── components/
│   │   ├── libraries/
│   │   │   └── ScanDialog.vue        # 三种扫描方式
│   │   ├── shell/
│   │   │   ├── ActivityPill.vue      # 全局活动条（改）
│   │   │   ├── AppShell.vue          # 启动事件流（改）
│   │   │   └── SidebarNav.vue        # 任务计数（改）
│   │   └── tasks/
│   │       ├── TaskDrawer.vue        # 任务详情 + 操作记录
│   │       └── TaskProgress.vue      # 确定/不确定进度
│   ├── domain/
│   │   ├── event.ts                  # SSE 事件 Zod schema
│   │   ├── plan.ts                   # 计划 schema（扩展）
│   │   └── task.ts                   # 任务/日志 schema（扩展）
│   ├── lib/
│   │   ├── task-filters.ts           # URL <-> 任务筛选
│   │   └── task.ts                   # 动作、耗时、失效范围
│   ├── pages/
│   │   ├── DashboardPage.vue         # 真实仪表盘（改）
│   │   ├── LibraryDetailPage.vue     # 扫描入口（改）
│   │   └── TasksPage.vue             # 任务中心（新建）
│   ├── stores/
│   │   └── activity.ts               # SSE 连接状态与跟踪任务
│   ├── navigation.ts                 # 工作分组加入任务中心
│   └── router/index.ts               # /tasks 路由
└── tests/
    ├── component/
    │   ├── activity-pill.spec.ts
    │   ├── app-shell.spec.ts         # 改
    │   ├── dashboard-page.spec.ts    # 改
    │   ├── library-detail-page.spec.ts # 改
    │   ├── scan-dialog.spec.ts
    │   ├── task-drawer.spec.ts
    │   ├── task-progress.spec.ts
    │   └── tasks-page.spec.ts
    ├── e2e/
    │   └── assets.spec.ts            # 扩展阶段 2 流程
    └── unit/
        ├── activity-store.spec.ts
        ├── api-query-keys.spec.ts    # 改
        ├── api-tasks.spec.ts
        ├── domain-task.spec.ts
        ├── events.spec.ts
        ├── i18n-stage2.spec.ts
        ├── task-activity.spec.ts
        ├── task-events.spec.ts
        ├── task-filters.spec.ts
        ├── task-helpers.spec.ts
        └── router-guards.spec.ts     # 改
```

---

### Task 1：任务领域 schema、API 模块、Query keys 与文案

**Files:**
- Modify: `frontend/src/domain/task.ts`
- Modify: `frontend/src/domain/plan.ts`
- Modify: `frontend/src/api/tasks.ts`
- Modify: `frontend/src/api/plans.ts`
- Modify: `frontend/src/api/query-keys.ts`
- Modify: `frontend/src/i18n/zh-CN.json`
- Test: `frontend/tests/unit/domain-task.spec.ts`
- Test: `frontend/tests/unit/api-tasks.spec.ts`
- Modify: `frontend/tests/unit/api-query-keys.spec.ts`
- Test: `frontend/tests/unit/i18n-stage2.spec.ts`

**Interfaces:**
- Consumes: 生成的 `components["schemas"]["TaskOut"]`、`ScanRequest`、`TaskLogOut`；阶段 0 的 `request` / `parseResponse` / `pagedSchema`。
- Produces:
  - `taskTypeSchema`、`taskStatusSchema`、`taskCountsSchema`、`taskParamsSchema`、`taskResultSchema`、`taskSummarySchema`、`taskDetailSchema`、`taskLogSchema`、`taskLogListSchema`；
  - `type TaskCounts`、`type TaskParams`、`type TaskResult`、`type TaskSummary`、`type Task`、`type TaskLog`；
  - `TASK_STATUSES`、`TASK_TYPES`（供 URL 解析校验）；
  - `type TaskFilters = { library_id?: number; status?: TaskStatus; type?: TaskType; page?: number; page_size?: number }`；
  - `listTasks(filters?: TaskFilters): Promise<PagedData<TaskSummary>>`；
  - `getTask(id: number): Promise<Task>`；
  - `scanLibrary(libraryId: number, body: ScanRequest): Promise<Task>`；
  - `cancelTask(id: number): Promise<Task>`；
  - `retryTask(id: number): Promise<Task>`；
  - `listTaskLogs(id: number, params?: { after_id?: number; limit?: number }): Promise<TaskLog[]>`；
  - `type ScanRequest = components["schemas"]["ScanRequest"]`；
  - `type PlanFilters = { library_id?: number; status?: PlanStatus; page?: number; page_size?: number }`；
  - `queryKeys.tasksRoot`、`queryKeys.tasks(filters)`、`queryKeys.task(id)`、`queryKeys.taskLogs(id)`、`queryKeys.plansRoot`、`queryKeys.plans(filters)`、`queryKeys.planRoot`、`queryKeys.plan(id)`、`queryKeys.seriesRoot`。

- [ ] **Step 1: 写失败的领域与 API 测试**

`frontend/tests/unit/domain-task.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { taskDetailSchema, taskLogSchema, taskSummarySchema } from "@/domain/task";

const base = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.5,
  created_at_ms: 1,
} as const;

describe("task schemas", () => {
  it("fills detail defaults when optional fields are absent", () => {
    const task = taskDetailSchema.parse(base);
    expect(task).toMatchObject({
      library_id: null,
      plan_id: null,
      retry_of_task_id: null,
      counts: {},
      params: {},
      result: null,
      error_code: null,
      error_message: null,
      cancel_requested: false,
      started_at_ms: null,
      finished_at_ms: null,
    });
  });

  it("keeps list summaries tolerant of missing optional fields", () => {
    expect(taskSummarySchema.parse(base)).toMatchObject({ id: 7, counts: {} });
  });

  it("parses a task log entry", () => {
    expect(
      taskLogSchema.parse({
        id: 1,
        task_id: 7,
        level: "info",
        message: "任务开始: scan",
        detail: { type: "scan" },
        created_at_ms: 2,
      }),
    ).toMatchObject({ message: "任务开始: scan", detail: { type: "scan" } });
  });

  it("rejects a malformed task", () => {
    expect(() => taskDetailSchema.parse({ ...base, status: "unknown" })).toThrow();
  });
});
```

`frontend/tests/unit/api-tasks.spec.ts`（沿用 `api-recent.spec.ts` 的 `jsonResponse` 与 `setCsrfToken` 清理方式）：

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { cancelTask, getTask, listTaskLogs, listTasks, retryTask, scanLibrary } from "@/api/tasks";
import { setCsrfToken } from "@/api/client";

const task = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.5,
  created_at_ms: 1,
};

afterEach(() => setCsrfToken(""));

describe("task api", () => {
  it("sends every list filter and parses the page", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { items: [task], total: 1, page: 2, page_size: 50 } }));
    vi.stubGlobal("fetch", fetchMock);

    const page = await listTasks({ status: "failed", type: "scan", library_id: 3, page: 2, page_size: 50 });

    expect(page.items[0]).toMatchObject({ id: 7, counts: {} });
    const url = new URL((fetchMock.mock.calls[0]![0] as Request).url);
    expect(url.pathname).toBe("/api/v1/tasks");
    expect(url.searchParams.get("status")).toBe("failed");
    expect(url.searchParams.get("type")).toBe("scan");
    expect(url.searchParams.get("library_id")).toBe("3");
    expect(url.searchParams.get("page")).toBe("2");
    expect(url.searchParams.get("page_size")).toBe("50");
  });

  it("creates a scan task with the request body", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: task }));
    vi.stubGlobal("fetch", fetchMock);

    await scanLibrary(5, { full: true });

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/libraries/5/scan");
    expect(request.method).toBe("POST");
    await expect(request.clone().json()).resolves.toEqual({ full: true });
  });

  it("gets, cancels and retries tasks", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(jsonResponse({ code: 0, data: task })));
    vi.stubGlobal("fetch", fetchMock);

    await getTask(7);
    await cancelTask(7);
    await retryTask(7);

    const calls = fetchMock.mock.calls.map((call) => call[0] as Request);
    expect(calls.map((call) => new URL(call.url).pathname)).toEqual([
      "/api/v1/tasks/7",
      "/api/v1/tasks/7/cancel",
      "/api/v1/tasks/7/retry",
    ]);
    expect(calls.map((call) => call.method)).toEqual(["GET", "POST", "POST"]);
  });

  it("pages task logs with after_id and limit", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: [] }));
    vi.stubGlobal("fetch", fetchMock);

    await listTaskLogs(7, { after_id: 10, limit: 500 });

    const url = new URL((fetchMock.mock.calls[0]![0] as Request).url);
    expect(url.pathname).toBe("/api/v1/tasks/7/logs");
    expect(url.searchParams.get("after_id")).toBe("10");
    expect(url.searchParams.get("limit")).toBe("500");
  });

  it("turns an unparseable task into a 50001 AppError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { id: 7 } })));
    await expect(getTask(7)).rejects.toMatchObject({ code: 50001 });
  });
});
```

`frontend/tests/unit/api-query-keys.spec.ts` 追加：

```ts
expect(queryKeys.tasksRoot).toEqual(["tasks"]);
expect(queryKeys.tasks({ page_size: 100, status: "running" })).toEqual([
  "tasks",
  { status: "running", page_size: 100 },
]);
expect(queryKeys.tasks({ status: "running", page_size: 100 })).toEqual(
  queryKeys.tasks({ page_size: 100, status: "running" }),
);
expect(queryKeys.task(7)).toEqual(["task", 7]);
expect(queryKeys.taskLogs(7)).toEqual(["taskLogs", 7]);
expect(queryKeys.plansRoot).toEqual(["plans"]);
expect(queryKeys.plans({ status: "draft", page_size: 5 })).toEqual([
  "plans",
  { status: "draft", page_size: 5 },
]);
expect(queryKeys.planRoot).toEqual(["plan"]);
expect(queryKeys.seriesRoot).toEqual(["series"]);
```

`frontend/tests/unit/i18n-stage2.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";

const t = (key: string): string => (i18n.global.te(key) ? i18n.global.t(key) : key);

describe("stage 2 copy", () => {
  it("defines every stage 2 key", () => {
    for (const key of [
      "nav.tasks",
      "dashboard.workQueue",
      "dashboard.queueEmpty",
      "dashboard.startScan",
      "dashboard.noSourcesTitle",
      "dashboard.noLibrariesTitle",
      "activity.running",
      "activity.runningProgress",
      "activity.runningAndFailed",
      "activity.failed",
      "activity.taskFinished",
      "activity.badge",
      "task.title",
      "task.emptyTitle",
      "task.detailTitle",
      "task.logs",
      "task.noLogs",
      "task.params",
      "task.result",
      "task.cancel",
      "task.retry",
      "task.filters.status",
      "task.pagination",
      "taskProgress.counts",
      "taskProgress.cancelRequested",
      "duration.seconds",
      "duration.minutes",
      "duration.hours",
      "library.scan",
      "library.scanTitle",
      "library.scanIncremental",
      "library.scanFull",
      "library.scanSubpath",
      "library.scanStarted",
    ]) {
      expect(t(key), key).not.toBe(key);
    }
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/domain-task.spec.ts tests/unit/api-tasks.spec.ts tests/unit/api-query-keys.spec.ts tests/unit/i18n-stage2.spec.ts`
Expected: FAIL，缺少 schema / API / key / 文案。

- [ ] **Step 3: 扩展 `src/domain/task.ts`**

实现要求：
- 导出 `taskTypeSchema` / `taskStatusSchema`（值见 §2.2）与 `TASK_TYPES = taskTypeSchema.options`、`TASK_STATUSES = taskStatusSchema.options`。
- `taskCountsSchema` 保持现有可选字段；`taskParamsSchema` 用 `z.looseObject`，字段 `path` / `sub_path` 为 `string.nullable().optional()`，`full` / `only_failed` 为 `boolean.optional()`，`mode` 为计划模式 enum optional，`series_id` / `plan_id` 为 int optional，`language` string optional。
- `taskResultSchema` 用 `z.looseObject`，包含 `plan_id`、`items`、`status`、`succeeded`、`skipped`、`failed`、`scanned_files`、`indexed`、`parsed`、`unrecognized`、`unchanged`、`excluded`、`non_video`、`series_count`、`missing`、`matched`、`low_confidence`、`unmatched`、`provider`、`subject_id`、`seasons`、`episodes`，全部 optional（数字字段 int）。
- `taskSummarySchema` 在现有字段外增加 **optional**：`library_id`、`plan_id`、`retry_of_task_id`、`params`、`result`、`error_code`、`cancel_requested`、`started_at_ms`、`finished_at_ms`。保留 `counts.default({})`。
- `taskDetailSchema` 在 summary 基础上用 `.extend` 给新增字段补默认值：`library_id: z.number().int().nullable().default(null)`、`plan_id` / `retry_of_task_id` 同理、`params: taskParamsSchema.default({})`、`result: taskResultSchema.nullable().default(null)`、`error_code: z.string().nullable().default(null)`、`cancel_requested: z.boolean().default(false)`、`started_at_ms` / `finished_at_ms: z.number().int().nullable().default(null)`；`type Task = z.infer<typeof taskDetailSchema>`。
- `taskLogSchema = z.looseObject({ id, task_id, level: z.string(), message: z.string(), detail: z.looseObject({}).default({}), created_at_ms })`；`taskLogListSchema = z.array(taskLogSchema)`。
- 保留 `TaskSummary` 名称，避免阶段 1 的 import 失效。

- [ ] **Step 4: 扩展 `src/domain/plan.ts`**

导出 `planModeSchema`、`planStatusSchema`（值见 §2.2），并在 `planSummarySchema` 增加 optional `library_id: z.number().int().optional()`；保留现有 `summary` 默认值。

- [ ] **Step 5: 扩展 API 模块**

`src/api/tasks.ts`：
- `TaskFilters` 如 Interfaces；`listTasks` 只把已定义字段写入 query。
- `getTask` / `cancelTask` / `retryTask` 用 `taskDetailSchema` 解析。
- `scanLibrary` 调用 `api.POST("/api/v1/libraries/{library_id}/scan", { params: { path: { library_id: libraryId } }, body })`。
- `listTaskLogs` 调用 `api.GET("/api/v1/tasks/{task_id}/logs", { params: { path: { task_id: id }, query } })`，query 只含已定义字段。

`src/api/plans.ts`：`PlanFilters` 增加 `status`、`page`；`listPlanSummaries` 同样只写已定义字段。

- [ ] **Step 6: 扩展 `src/api/query-keys.ts`**

实现 `normalizeFilters` 辅助函数（按键名字母序写入，跳过 `undefined`），用于 `tasks(filters)` 与 `plans(filters)`；`recentTasks` / `recentPlans` 保持阶段 1 的精确值与键顺序。新增 `task`, `taskLogs`, `tasksRoot`, `plansRoot`, `plan`, `planRoot`, `seriesRoot`。

- [ ] **Step 7: 扩展 `src/i18n/zh-CN.json`**

追加/修改以下 key（值必须与这里一致；未列出的阶段 0–1 key 保持不变）：

```json
{
  "nav": { "tasks": "任务中心" },
  "dashboard": {
    "title": "仪表盘",
    "workQueue": "工作队列",
    "queueEmpty": "当前没有需要处理的工作。",
    "reviewPending": "待审核",
    "draftPlans": "草稿计划",
    "running": "运行中",
    "failed": "失败",
    "taskRunningRow": "任务 #{id}（{type}）进行中",
    "taskFailedRow": "任务 #{id}（{type}）失败",
    "reviewPendingRow": "{library} 有 {count} 个剧集等待审核",
    "draftPlanRow": "计划 #{id} 已生成，尚未确认",
    "viewTask": "查看任务",
    "viewLibrary": "查看媒体库",
    "libraries": "媒体库",
    "libraryMeta": "{series} 剧集 / {episodes} 单集 / {pending} 待审核",
    "startScan": "开始扫描",
    "noSourcesTitle": "先添加媒体源端点",
    "noSourcesBody": "添加一个本地目录或 OpenList 实例，然后创建媒体库。",
    "goToSources": "添加媒体源端点",
    "noLibrariesTitle": "还没有媒体库",
    "noLibrariesBody": "源端点已经就绪，下一步创建媒体库。",
    "goToLibraries": "创建媒体库",
    "queueLoadError": "无法加载工作队列"
  },
  "activity": {
    "idle": "空闲",
    "offline": "离线，正在重连",
    "running": "{count} 个任务运行中",
    "runningProgress": "{count} 个任务运行中，最高 {percent}%",
    "runningAndFailed": "{running} 个任务运行中，{failed} 个失败",
    "failed": "{count} 个任务失败",
    "taskFinished": "{type}：{status}",
    "badge": "{count} 个任务",
    "openTask": "打开任务详情"
  },
  "task": {
    "title": "任务中心",
    "description": "所有后台工作：扫描、匹配、刮削、计划与执行。",
    "emptyTitle": "还没有后台任务",
    "emptyBody": "扫描媒体库后会在这里看到进度。",
    "detailTitle": "任务 #{id}",
    "detailDescription": "参数、计数、结果与操作记录。",
    "logs": "操作记录",
    "noLogs": "暂无操作记录。",
    "params": "参数",
    "result": "结果",
    "counts": "计数",
    "noParams": "无参数",
    "noResult": "无结果",
    "retryOf": "重试自任务 #{id}",
    "createdAt": "创建时间",
    "startedAt": "开始时间",
    "finishedAt": "结束时间",
    "duration": "耗时",
    "library": "媒体库",
    "view": "详情",
    "cancel": "取消任务",
    "retry": "重试",
    "cancelled": "已请求取消，任务将在当前步骤后停止",
    "retried": "已创建重试任务",
    "filters": { "status": "状态", "type": "类型", "library": "媒体库", "all": "全部" },
    "pageSize": "每页",
    "pagination": "第 {page} / {pages} 页",
    "total": "共 {total} 条",
    "previousPage": "上一页",
    "nextPage": "下一页",
    "logLevel": { "info": "信息", "warning": "警告", "error": "错误" }
  },
  "taskProgress": {
    "pending": "等待中",
    "indeterminate": "进行中",
    "percent": "{percent}%",
    "counts": "{percent}%，{done} / {total}",
    "cancelRequested": "已请求取消，将在当前条目完成后停止"
  },
  "duration": {
    "seconds": "{seconds} 秒",
    "minutes": "{minutes} 分 {seconds} 秒",
    "hours": "{hours} 小时 {minutes} 分"
  },
  "library": {
    "scan": "开始扫描",
    "scanTitle": "开始扫描",
    "scanDescription": "扫描只读取文件并更新索引，不会重命名或写入媒体文件。",
    "scanMode": "扫描方式",
    "scanIncremental": "增量扫描",
    "scanIncrementalHint": "只处理新增或修改的文件。",
    "scanFull": "强制全量扫描",
    "scanFullHint": "重新索引全部文件，耗时更长。",
    "scanSubpath": "扫描子目录",
    "scanSubpathHint": "只扫描库根路径下的这个子目录。",
    "scanPath": "子目录路径",
    "scanStart": "开始扫描",
    "scanStarted": "扫描任务已创建",
    "scanReadOnlyNote": "只读媒体库仍可扫描；扫描不会写入媒体文件。",
    "noTasks": "本库还没有任务。"
  }
}
```

注意：`dashboard.stageNote` 删除；`library.noTasks` 改为新值。`validation.pathRequired` / `pathAbsolute` / `pathIllegal` 复用于扫描子目录。

- [ ] **Step 8: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/domain-task.spec.ts tests/unit/api-tasks.spec.ts tests/unit/api-recent.spec.ts tests/unit/api-query-keys.spec.ts tests/unit/i18n-stage2.spec.ts && pnpm typecheck && pnpm lint && pnpm format:check`
Expected: PASS。

- [ ] **Step 9: 提交**

```bash
git add frontend/src/domain frontend/src/api frontend/src/i18n/zh-CN.json frontend/tests/unit
git commit -m "feat(frontend): add stage 2 task schemas and api modules

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2：任务展示与动作规则

**Files:**
- Create: `frontend/src/lib/task.ts`
- Test: `frontend/tests/unit/task-helpers.spec.ts`

**Interfaces:**
- Consumes: `TaskStatus`、`TaskType`（`@/lib/labels`）、`TaskSummary`、`queryKeys`。
- Produces:
  - `canCancel(status: TaskStatus): boolean` — `pending` / `running`；
  - `canRetry(status: TaskStatus): boolean` — `failed` / `canceled` / `interrupted` / `partial`；
  - `planIdForTask(task: Pick<TaskSummary, "plan_id" | "result">): number | null` — 优先 `plan_id`，否则 `result.plan_id`；
  - `progressPercent(progress: number): number` — clamp 到 0–100 的整数；
  - `type DurationText = { key: "duration.seconds"; seconds: number } | { key: "duration.minutes"; minutes: number; seconds: number } | { key: "duration.hours"; hours: number; minutes: number }`；
  - `durationText(ms: number): DurationText`；
  - `activeDurationMs(task: Pick<TaskSummary, "status" | "started_at_ms" | "finished_at_ms" | "created_at_ms">, now?: number): number`；
  - `invalidationsForTaskType(type: TaskType): readonly (readonly string[])[]`。

- [ ] **Step 1: 写失败测试**

```ts
import { describe, expect, it } from "vitest";
import { queryKeys } from "@/api/query-keys";
import {
  activeDurationMs,
  canCancel,
  canRetry,
  durationText,
  invalidationsForTaskType,
  planIdForTask,
  progressPercent,
} from "@/lib/task";

describe("task actions", () => {
  it("allows cancel only for pending and running", () => {
    expect(canCancel("pending")).toBe(true);
    expect(canCancel("running")).toBe(true);
    expect(canCancel("succeeded")).toBe(false);
    expect(canCancel("failed")).toBe(false);
  });

  it("allows retry for every backend-retryable status", () => {
    for (const status of ["failed", "canceled", "interrupted", "partial"] as const) {
      expect(canRetry(status)).toBe(true);
    }
    for (const status of ["pending", "running", "succeeded"] as const) {
      expect(canRetry(status)).toBe(false);
    }
  });

  it("finds a plan id on the task or in its result", () => {
    expect(planIdForTask({ plan_id: 4, result: null })).toBe(4);
    expect(planIdForTask({ plan_id: null, result: { plan_id: 9 } })).toBe(9);
    expect(planIdForTask({ plan_id: null, result: null })).toBeNull();
  });
});

describe("progress and duration", () => {
  it("clamps progress to an integer percent", () => {
    expect(progressPercent(-1)).toBe(0);
    expect(progressPercent(0.726)).toBe(73);
    expect(progressPercent(2)).toBe(100);
  });

  it("formats durations in seconds, minutes and hours", () => {
    expect(durationText(5_000)).toEqual({ key: "duration.seconds", seconds: 5 });
    expect(durationText(65_000)).toEqual({ key: "duration.minutes", minutes: 1, seconds: 5 });
    expect(durationText(3_660_000)).toEqual({ key: "duration.hours", hours: 1, minutes: 1 });
  });

  it("uses the finish time when finished and now while running", () => {
    expect(
      activeDurationMs({ status: "succeeded", started_at_ms: 1_000, finished_at_ms: 6_000, created_at_ms: 0 }),
    ).toBe(5_000);
    expect(
      activeDurationMs({ status: "running", started_at_ms: 1_000, finished_at_ms: null, created_at_ms: 0 }, 8_000),
    ).toBe(7_000);
    expect(
      activeDurationMs({ status: "pending", started_at_ms: null, finished_at_ms: null, created_at_ms: 2_000 }, 8_000),
    ).toBe(6_000);
  });
});

describe("task invalidation ranges", () => {
  it.each([
    ["scan", [queryKeys.libraries, queryKeys.libraryRoot, queryKeys.tasksRoot]],
    ["match", [queryKeys.seriesRoot, queryKeys.tasksRoot]],
    ["scrape", [queryKeys.seriesRoot, queryKeys.tasksRoot]],
    ["plan", [queryKeys.plansRoot, queryKeys.tasksRoot]],
    ["execute", [queryKeys.planRoot, queryKeys.plansRoot, queryKeys.tasksRoot]],
    ["undo", [queryKeys.planRoot, queryKeys.plansRoot, queryKeys.tasksRoot]],
    ["cleanup", [queryKeys.tasksRoot]],
  ] as const)("invalidates the right keys for %s", (type, expected) => {
    expect(invalidationsForTaskType(type)).toEqual(expected);
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/task-helpers.spec.ts`
Expected: FAIL，缺少 `@/lib/task`。

- [ ] **Step 3: 实现 `src/lib/task.ts`**

实现要求：
- `durationText`：`ms < 60_000` → 秒（至少 0）；`< 3_600_000` → 分 + 秒；否则小时 + 分（秒舍去）。
- `activeDurationMs`：优先 `finished_at_ms - started_at_ms`；运行中 `now - started_at_ms`；没有 `started_at_ms` 时 `now - created_at_ms`；结果不小于 0。
- `invalidationsForTaskType` 返回 `queryKeys` 中的常量数组（顺序与测试一致）。`match` / `scrape` 失效 `seriesRoot`，即使阶段 3 才用到。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/task-helpers.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/lib/task.ts frontend/tests/unit/task-helpers.spec.ts
git commit -m "feat(frontend): add task action and duration rules

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3：SSE 客户端与活动状态 Store

**Files:**
- Create: `frontend/src/domain/event.ts`
- Create: `frontend/src/api/events.ts`
- Create: `frontend/src/stores/activity.ts`
- Test: `frontend/tests/unit/events.spec.ts`
- Test: `frontend/tests/unit/activity-store.spec.ts`

**Interfaces:**
- Consumes: `taskTypeSchema` / `taskStatusSchema` / `taskCountsSchema`（Task 1）、`planStatusSchema`（Task 1）。
- Produces:
  - `taskProgressEventSchema`、`taskFinishedEventSchema`、`planProgressEventSchema`、`planFinishedEventSchema`；
  - `type TaskProgressEvent`、`TaskFinishedEvent`、`PlanProgressEvent`、`PlanFinishedEvent`；
  - `interface EventHandlers { onOpen?(): void; onError?(): void; onHeartbeat?(): void; onResync?(): void; onTaskProgress?(event: TaskProgressEvent): void; onTaskFinished?(event: TaskFinishedEvent): void; onPlanProgress?(event: PlanProgressEvent): void; onPlanFinished?(event: PlanFinishedEvent): void }`；
  - `connectEvents(handlers: EventHandlers, url?: string): EventSource | null`；
  - `type ConnectionState = "idle" | "connecting" | "open" | "offline"`；
  - `useActivityStore()`，状态与动作见下。

- [ ] **Step 1: 写失败的 SSE 与 Store 测试**

`frontend/tests/unit/events.spec.ts`：

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { connectEvents } from "@/api/events";

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  readonly listeners = new Map<string, ((event: MessageEvent) => void)[]>();
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  closed = false;
  constructor(
    readonly url: string,
    readonly init?: EventSourceInit,
  ) {
    FakeEventSource.instances.push(this);
  }
  addEventListener(name: string, listener: (event: MessageEvent) => void): void {
    const list = this.listeners.get(name) ?? [];
    list.push(listener);
    this.listeners.set(name, list);
  }
  emit(name: string, data: unknown): void {
    for (const listener of this.listeners.get(name) ?? []) {
      listener(new MessageEvent(name, { data: JSON.stringify(data) }));
    }
  }
  close(): void {
    this.closed = true;
  }
}

afterEach(() => {
  vi.unstubAllGlobals();
  FakeEventSource.instances = [];
});

describe("connectEvents", () => {
  it("returns null when EventSource is unavailable", () => {
    vi.stubGlobal("EventSource", undefined);
    expect(connectEvents({})).toBeNull();
  });

  it("connects with credentials and dispatches parsed events", () => {
    vi.stubGlobal("EventSource", FakeEventSource);
    const onTaskProgress = vi.fn();
    const onTaskFinished = vi.fn();
    const onHeartbeat = vi.fn();
    const onResync = vi.fn();

    connectEvents({ onTaskProgress, onTaskFinished, onHeartbeat, onResync });
    const source = FakeEventSource.instances[0]!;
    expect(source.url).toBe("/api/v1/events");
    expect(source.init?.withCredentials).toBe(true);

    source.emit("task.progress", {
      task_id: 7, type: "scan", status: "running", progress: 0.5, counts: {}, message: "扫描中",
    });
    source.emit("task.finished", { task_id: 7, type: "scan", status: "succeeded", error: null });
    source.emit("heartbeat", {});
    source.emit("resync", {});

    expect(onTaskProgress).toHaveBeenCalledWith(expect.objectContaining({ task_id: 7, progress: 0.5 }));
    expect(onTaskFinished).toHaveBeenCalledWith(expect.objectContaining({ status: "succeeded" }));
    expect(onHeartbeat).toHaveBeenCalledTimes(1);
    expect(onResync).toHaveBeenCalledTimes(1);
  });

  it("ignores malformed payloads", () => {
    vi.stubGlobal("EventSource", FakeEventSource);
    const onTaskProgress = vi.fn();
    connectEvents({ onTaskProgress });
    const source = FakeEventSource.instances[0]!;

    source.emit("task.progress", { task_id: "not-a-number" });
    source.listeners.get("task.progress")![0]!(new MessageEvent("task.progress", { data: "{" }));

    expect(onTaskProgress).not.toHaveBeenCalled();
  });

  it("forwards open and error", () => {
    vi.stubGlobal("EventSource", FakeEventSource);
    const onOpen = vi.fn();
    const onError = vi.fn();
    connectEvents({ onOpen, onError });
    const source = FakeEventSource.instances[0]!;

    source.onopen?.();
    source.onerror?.();

    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(onError).toHaveBeenCalledTimes(1);
  });
});
```

`frontend/tests/unit/activity-store.spec.ts`：

```ts
import { beforeEach, describe, expect, it } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useActivityStore } from "@/stores/activity";

beforeEach(() => setActivePinia(createPinia()));

describe("activity store", () => {
  it("moves through connecting, open and offline", () => {
    const store = useActivityStore();
    expect(store.connection).toBe("idle");

    store.markConnecting(100);
    expect(store.connection).toBe("connecting");
    expect(store.startedAt).toBe(100);

    store.markOpen(200);
    expect(store.connection).toBe("open");
    expect(store.lastEventAt).toBe(200);

    store.markOffline();
    expect(store.connection).toBe("offline");
    expect(store.isOffline).toBe(true);
  });

  it("tracks tasks without duplicates and forgets them", () => {
    const store = useActivityStore();
    store.trackTask(7);
    store.trackTask(7);
    store.trackTask(8);
    expect(store.trackedTaskIds).toEqual([7, 8]);

    store.untrackTask(7);
    expect(store.trackedTaskIds).toEqual([8]);

    store.reset();
    expect(store.connection).toBe("idle");
    expect(store.trackedTaskIds).toEqual([]);
    expect(store.lastEventAt).toBeNull();
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/events.spec.ts tests/unit/activity-store.spec.ts`
Expected: FAIL，缺少 `@/api/events` 与 `@/stores/activity`。

- [ ] **Step 3: 实现事件 schema 与客户端**

`src/domain/event.ts`：
- `taskProgressEventSchema = z.looseObject({ task_id: z.number().int(), type: taskTypeSchema, status: taskStatusSchema, progress: z.number(), counts: taskCountsSchema.default({}), message: z.string().nullable().optional() })`；
- `taskFinishedEventSchema = z.looseObject({ task_id: int, type, status, error: z.string().nullable().default(null) })`；
- `planProgressEventSchema = z.looseObject({ plan_id: int, status: planStatusSchema, done: int, total: int, failed: int })`；
- `planFinishedEventSchema = z.looseObject({ plan_id: int, status: planStatusSchema, summary: z.looseObject({}).default({}) })`。

`src/api/events.ts`：
- `connectEvents` 在 `typeof EventSource === "undefined"` 时返回 `null`；
- 创建 `new EventSource(url, { withCredentials: true })`；
- 用 `addEventListener` 注册六个事件名；`heartbeat` / `resync` 不解析 payload；其余用 `safeParse`，失败时静默忽略（`console` 不输出，避免测试噪声）；
- 设置 `onopen` / `onerror`；
- 返回 source，由调用方 `close()`。

- [ ] **Step 4: 实现 `src/stores/activity.ts`**

Pinia setup store：
- `connection = ref<ConnectionState>("idle")`、`lastEventAt = ref<number | null>(null)`、`startedAt = ref<number | null>(null)`、`trackedTaskIds = ref<number[]>([])`；
- `isOffline = computed(() => connection.value === "offline")`；
- `markConnecting(now = Date.now())`：`connection = "connecting"`，`startedAt = now`，`lastEventAt = null`；
- `markOpen(now = Date.now())`：`connection = "open"`，`lastEventAt = now`；
- `markOffline()`：`connection = "offline"`；
- `touch(now = Date.now())`：`lastEventAt = now`；
- `trackTask(id)` 去重；`untrackTask(id)` 过滤；`reset()` 恢复初始值。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/events.spec.ts tests/unit/activity-store.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/domain/event.ts frontend/src/api/events.ts frontend/src/stores/activity.ts frontend/tests/unit/events.spec.ts frontend/tests/unit/activity-store.spec.ts
git commit -m "feat(frontend): add sse client and activity store

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4：事件流 composable、轮询回退与任务计数

**Files:**
- Create: `frontend/src/composables/useTaskEvents.ts`
- Create: `frontend/src/composables/useTaskActivity.ts`
- Test: `frontend/tests/unit/task-events.spec.ts`
- Test: `frontend/tests/unit/task-activity.spec.ts`

**Interfaces:**
- Consumes: `connectEvents`、`useActivityStore`、`invalidationsForTaskType`、`queryKeys`、`listTasks`、`taskTypeLabelKey` / `taskStatusLabelKey`、`useToastStore`。
- Produces:
  - `interface UseTaskEventsOptions { enabled?: boolean; now?: () => number }`；
  - `useTaskEvents(options?: UseTaskEventsOptions): { stop(): void }`；
  - `useTaskActivity(): { runningTasks: ComputedRef<TaskSummary[]>; runningCount: ComputedRef<number>; failedCount: ComputedRef<number>; currentTask: ComputedRef<TaskSummary | null> }`。

- [ ] **Step 1: 写失败的事件流测试**

`frontend/tests/unit/task-events.spec.ts`（使用 FakeEventSource 与 QueryClient；`vi.useFakeTimers()` + `vi.setSystemTime`）。测试脚手架如下，后续用例都基于它：

```ts
async function mountHarness(options: { enabled?: boolean } = {}) {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-11-26T00:00:00Z"));
  vi.stubGlobal("EventSource", FakeEventSource);
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  const queryPlugin = { install(app: App) { app.use(VueQueryPlugin, { queryClient }); } };
  const Harness = defineComponent({
    setup() {
      useTaskEvents(options);
      return () => h("div");
    },
  });
  const wrapper = mount(Harness, { global: { plugins: [i18n, pinia, queryPlugin] } });
  await flushPromises();
  return { wrapper, queryClient, store: useActivityStore(pinia) };
}
```
it("updates task caches from progress events", async () => {
  const { queryClient, store } = await mountHarness();
  queryClient.setQueryData(queryKeys.tasks({ status: "running", page_size: 100 }), {
    items: [{ id: 7, type: "scan", status: "running", progress: 0.1, counts: {}, created_at_ms: 1 }],
    total: 1, page: 1, page_size: 100,
  });
  queryClient.setQueryData(queryKeys.task(7), { id: 7, type: "scan", status: "running", progress: 0.1, counts: {}, created_at_ms: 1 });

  FakeEventSource.instances[0]!.emit("task.progress", {
    task_id: 7, type: "scan", status: "running", progress: 0.5,
    counts: { done: 5, total: 10 }, message: "扫描中 5/10",
  });

  expect(queryClient.getQueryData(queryKeys.task(7))).toMatchObject({ progress: 0.5 });
  expect(queryClient.getQueryData(queryKeys.tasks({ status: "running", page_size: 100 }))).toMatchObject({
    items: [{ id: 7, progress: 0.5, counts: { done: 5, total: 10 } }],
  });
  expect(store.trackedTaskIds).toContain(7);
});

it("coalesces progress updates to one cache write per 500ms", async () => {
  const { queryClient } = await mountHarness();
  queryClient.setQueryData(queryKeys.task(7), {
    id: 7, type: "scan", status: "running", progress: 0, counts: {}, created_at_ms: 1,
  });
  const source = FakeEventSource.instances[0]!;

  source.emit("task.progress", { task_id: 7, type: "scan", status: "running", progress: 0.2, counts: {} });
  source.emit("task.progress", { task_id: 7, type: "scan", status: "running", progress: 0.4, counts: {} });
  expect(queryClient.getQueryData(queryKeys.task(7))).toMatchObject({ progress: 0.2 });

  await vi.advanceTimersByTimeAsync(500);
  expect(queryClient.getQueryData(queryKeys.task(7))).toMatchObject({ progress: 0.4 });
});

it("invalidates by task type 600ms after task.finished", async () => {
  const { queryClient } = await mountHarness();
  const invalidate = vi.spyOn(queryClient, "invalidateQueries");

  FakeEventSource.instances[0]!.emit("task.finished", {
    task_id: 7, type: "execute", status: "succeeded", error: null,
  });
  expect(invalidate).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(600);

  const keys = invalidate.mock.calls.map((call) => call[0]?.queryKey);
  expect(keys).toEqual(expect.arrayContaining([
    queryKeys.planRoot, queryKeys.plansRoot, queryKeys.tasksRoot, queryKeys.taskLogs(7),
  ]));
});

it("goes offline on error and polls every 5s, pausing while hidden", async () => {
  const { queryClient, store } = await mountHarness();
  const invalidate = vi.spyOn(queryClient, "invalidateQueries");
  FakeEventSource.instances[0]!.onerror?.();
  expect(store.connection).toBe("offline");

  await vi.advanceTimersByTimeAsync(5_000);
  expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });

  invalidate.mockClear();
  Object.defineProperty(document, "hidden", { configurable: true, value: true });
  await vi.advanceTimersByTimeAsync(5_000);
  expect(invalidate).not.toHaveBeenCalled();
  Object.defineProperty(document, "hidden", { configurable: true, value: false });
});

it("marks offline when no heartbeat arrives for 15s", async () => {
  const { store } = await mountHarness();
  expect(store.connection).toBe("connecting");
  await vi.advanceTimersByTimeAsync(21_000);
  expect(store.connection).toBe("offline");
});

it("returns online and stops polling on heartbeat", async () => {
  const { store } = await mountHarness();
  FakeEventSource.instances[0]!.onerror?.();
  expect(store.connection).toBe("offline");

  FakeEventSource.instances[0]!.emit("heartbeat", {});
  expect(store.connection).toBe("open");
});

it("closes the source and resets the store on unmount", async () => {
  const { wrapper, store } = await mountHarness();
  wrapper.unmount();
  expect(FakeEventSource.instances[0]!.closed).toBe(true);
  expect(store.connection).toBe("idle");
});
```

`frontend/tests/unit/task-activity.spec.ts`：

```ts
it("exposes running and failed counts plus a current task", async () => {
  vi.mocked(listTasks).mockImplementation(async (filters) => {
    if (filters?.status === "running") {
      return { items: [runningTask], total: 2, page: 1, page_size: 100 };
    }
    return { items: [failedTask], total: 1, page: 1, page_size: 1 };
  });

  const { result } = mountHarness();
  await flushPromises();

  expect(result.runningCount.value).toBe(2);
  expect(result.failedCount.value).toBe(1);
  expect(result.currentTask.value?.id).toBe(7);
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/task-events.spec.ts tests/unit/task-activity.spec.ts`
Expected: FAIL，缺少 composables。

- [ ] **Step 3: 实现 `useTaskEvents`**

行为要求：
- 在 `onMounted` 后启动；`onScopeDispose` / `onUnmounted` 清理（关闭 source、两个定时器、`visibilitychange` 监听），并 `store.reset()`。
- 若 `enabled === false` 或 `connectEvents` 返回 `null`，不改变 store（保持 idle），不创建定时器。
- 启动：`store.markConnecting(now())`；`connectEvents({...})`。
- 事件处理：
  - `onOpen` → `store.markOpen(now())`；失效 `tasksRoot`、`plansRoot`、`libraries`、`libraryRoot`（重连补齐断线期间的数据）。
  - `onHeartbeat` → `store.touch(now())`；若离线则 `markOpen` 并停止轮询。
  - `onTaskProgress(event)` → `touch`；`markOpen`（如果离线）并停止轮询；`store.trackTask(task_id)`；对每个 `task_id` 以 500ms 为窗口合并缓存写入：距上次写入不足 500ms 时只记录最新事件，并在窗口结束时用最新值写入（领先事件立即写入）；更新 `queryKeys.task(id)` 与所有 `tasksRoot` 列表缓存中的对应任务（status / progress / counts）。
  - `onTaskFinished(event)` → 先冲刷该任务尚未写入的进度事件并取消合并定时器；`touch`；更新任务缓存；`store.untrackTask`；推送 toast（`succeeded` → success，`partial` / `canceled` / `interrupted` → info，`failed` → error，文案 `activity.taskFinished`，参数为类型与状态标签）；`setTimeout(600)` 后按 `invalidationsForTaskType` 失效，并额外失效 `queryKeys.task(id)` 与 `queryKeys.taskLogs(id)`。
  - `onPlanProgress` → 失效 `planRoot`（前缀 `["plan"]` 与列表）；`onPlanFinished` → 失效 `planRoot`、`plansRoot`。
  - `onResync` → 失效所有根 key（libraries / libraryRoot / tasksRoot / plansRoot / seriesRoot）。
  - `onError` → `store.markOffline()` 并 `startPolling()`。
- Watchdog：`setInterval(5_000)`；若 `now() - (lastEventAt ?? startedAt) > 15_000` 且未离线 → `markOffline()` + `startPolling()`。
- Polling：`setInterval(5_000)`；每次若 `document.hidden` 为 true 则跳过；否则失效 `tasksRoot`，并对 `store.trackedTaskIds` 中的每个 id 失效 `task(id)` / `taskLogs(id)`。`document.hidden` 变化为可见且离线时立即执行一次失效。
- `stop()` 幂等。

- [ ] **Step 4: 实现 `useTaskActivity`**

两个查询：
- `queryKeys.tasks({ status: "running", page_size: 100 })` → `listTasks({ status: "running", page_size: 100 })`；
- `queryKeys.tasks({ status: "failed", page_size: 1 })` → `listTasks({ status: "failed", page_size: 1 })`。
`staleTime: 5_000`，失败时不抛出（computed 回退空数组 / 0）。`currentTask` 优先第一个 running，否则 failed 列表第一项。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/task-events.spec.ts tests/unit/task-activity.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/composables frontend/tests/unit/task-events.spec.ts frontend/tests/unit/task-activity.spec.ts
git commit -m "feat(frontend): wire sse events into query cache and polling

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5：任务进度条与任务详情抽屉

**Files:**
- Create: `frontend/src/components/tasks/TaskProgress.vue`
- Create: `frontend/src/components/tasks/TaskDrawer.vue`
- Test: `frontend/tests/component/task-progress.spec.ts`
- Test: `frontend/tests/component/task-drawer.spec.ts`

**Interfaces:**
- Consumes: `Drawer`、`AppButton`、`StatusBadge`、`formatCount`、`formatDateTime`、`durationText` / `activeDurationMs` / `canCancel` / `canRetry`、`taskTypeLabelKey` / `taskStatusLabelKey` / `toneForTaskStatus`、`getTask` / `listTaskLogs` / `cancelTask` / `retryTask`、`queryKeys`、`translateError`、`useToastStore`。
- Produces:
  - `TaskProgress` props `{ progress: number; status: TaskStatus; counts?: TaskCounts; cancelRequested?: boolean }`；
  - `TaskDrawer` props `{ open: boolean; taskId: number | null }`；emits `update:open`, `retried(task: Task)`。

- [ ] **Step 1: 写失败测试**

`task-progress.spec.ts`：
- `progress=0.72, counts={done:42118,total:51204}` → 文本含 `72%` 与 `42,118 / 51,204`；`role="progressbar"` 的 `aria-valuenow="72"`、`aria-valuemin="0"`、`aria-valuemax="100"`。
- `progress=0, status="running"` → 不确定态 class / 文本“进行中”，不显示假百分比。
- `progress=0.5, cancelRequested` → 显示 `taskProgress.cancelRequested`，tone 为 warning。
- `progress=1, status="succeeded"` → tone success。
- `progress=-1` / `2` → aria 分别 clamp 到 0 / 100。

`task-drawer.spec.ts`（mock `@/api/tasks`）：
- 打开 `taskId=7`：显示 `任务 #7`、类型“扫描”、状态“已完成”、计数、参数 `path` 值、结果 `indexed` 值、创建/开始/结束时间与耗时。
- `listTaskLogs` 返回两条日志 → 显示“操作记录”、消息与级别标签；空数组 → “暂无操作记录。”
- 增量拉取：首次调用 `{ after_id: 0, limit: 500 }`；返回 id 1、2 后，推进 3 秒触发第二次调用 `{ after_id: 2, limit: 500 }`，新条目追加而不是重复显示旧的。
- `status="running"` → “取消任务”可见、调用 `cancelTask(7)`、toast `task.cancelled`、失效 `tasksRoot`。
- `status="failed"` → “重试”可见、调用 `retryTask(7)`、emit `retried`、toast `task.retried`。
- `status="succeeded"` → 两个动作都不显示。
- `getTask` 404 → 抽屉内显示 `translateError` 文案，不空白。
- `task.params={}` / `result=null` → 显示“无参数”/“无结果”。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/task-progress.spec.ts tests/component/task-drawer.spec.ts`
Expected: FAIL，组件不存在。

- [ ] **Step 3: 实现 `TaskProgress.vue`**

要求：
- 根元素 `data-tone`（success / info / warning / danger / muted）由状态与 `cancelRequested` 决定：`cancelRequested` → warning；`failed` → danger；`succeeded` → success；`running` → info；`pending` / `canceled` / `interrupted` → muted（`partial` → warning）。
- `role="progressbar"` 容器，`aria-valuenow` 为 `progressPercent`，`aria-valuemin="0"`，`aria-valuemax="100"`，`aria-label` 用状态标签。
- 条高 2px，`width` 过渡 200ms `ease-out`；`running && progress === 0` 时使用 1.2s 往返动画；`prefers-reduced-motion: reduce` 时动画时长 0.01ms。
- 文本：
  - `pending` → `taskProgress.pending`；
  - `running && progress === 0` → `taskProgress.indeterminate`；
  - `counts.done` 与 `counts.total` 都有 → `taskProgress.counts`（`percent`、`done`、`total` 经 `formatCount`）；
  - 否则 → `taskProgress.percent`；
  - `cancelRequested` 时追加 `taskProgress.cancelRequested`（同一行，用空格分隔）。
- 不使用颜色作为唯一信号（文本始终存在）。

- [ ] **Step 4: 实现 `TaskDrawer.vue`**

要求：
- 复用 `Drawer`，标题 `t("task.detailTitle", { id })`，描述 `task.detailDescription`。
- `getTask(taskId)` 查询：`enabled` 仅在 `open && taskId !== null`；任务为 `pending` / `running` 时 `refetchInterval` 3000，否则 false；`queryKey` 用 `queryKeys.task(taskId)`，`taskId=null` 时用 `["task", "none"]` 占位。
- 操作记录使用 `after_id` 增量拉取，不在每次刷新时重下全量：
  - 组件维护 `logEntries = ref<TaskLog[]>([])` 与 `lastLogId = ref(0)`；
  - `loadLogs()` 调 `listTaskLogs(taskId, { after_id: lastLogId, limit: 500 })`，把新条目追加到 `logEntries`，并用最后一条的 `id` 更新 `lastLogId`；
  - `open` / `taskId` 变化时清空 `logEntries`、`lastLogId = 0` 并立即加载一次；
  - 任务为 `pending` / `running` 时每 3 秒调用一次 `loadLogs()`；任务结束后再补一次，停止轮询；
  - 加载失败在抽屉内显示 `translateError`，已有条目保留。
- 任务信息：状态徽标（`StatusBadge` + `toneForTaskStatus`）、类型、媒体库 id、`retry_of_task_id`（`task.retryOf`）、创建/开始/结束时间（`formatDateTime`）、耗时（`durationText(activeDurationMs(task))` + `t`）。
- 计数：`counts` 的非空键以 `dl` 展示；`params` / `result` 用通用键值列表，值不是字符串时 `JSON.stringify`；空对象显示 `task.noParams` / `task.noResult`。
- 错误：`error_code` + `error_message` 以 `Banner tone="danger"` 展示；查询失败用 `translateError` 文案。
- 操作记录：`<ol>`，每条显示 `formatDateTime(created_at_ms)`、级别标签（`task.logLevel.*`，未知级别原样显示）、消息、非空 `detail` 的 `<pre>`；空显示 `task.noLogs`。
- 动作：`canCancel` 显示“取消任务”（secondary）；`canRetry` 显示“重试”（secondary）。使用 `useMutation`，提交中按钮 `loading`；成功后：
  - 取消：`setQueryData(task(id), updated)`，失效 `tasksRoot`，toast `task.cancelled`；
  - 重试：失效 `tasksRoot`，toast `task.retried`，emit `retried`。
  - 失败用 `translateError` 在动作区域显示 `role="alert"`。
- 动作不默认聚焦；抽屉关闭时焦点由 Reka UI 返回触发元素。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/task-progress.spec.ts tests/component/task-drawer.spec.ts && pnpm typecheck && pnpm lint && pnpm format:check`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/components/tasks frontend/tests/component/task-progress.spec.ts frontend/tests/component/task-drawer.spec.ts
git commit -m "feat(frontend): add task progress and detail drawer

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6：任务中心页面、路由与导航

**Files:**
- Create: `frontend/src/lib/task-filters.ts`
- Create: `frontend/src/pages/TasksPage.vue`
- Modify: `frontend/src/router/index.ts`
- Modify: `frontend/src/navigation.ts`
- Modify: `frontend/tests/unit/router-guards.spec.ts`
- Test: `frontend/tests/unit/task-filters.spec.ts`
- Test: `frontend/tests/component/tasks-page.spec.ts`

**Interfaces:**
- Consumes: `listTasks` / `listLibraries`、`queryKeys`、`TASK_STATUSES` / `TASK_TYPES`、`TaskProgress`、`TaskDrawer`、`StatusBadge`、`RelativeTime`、`canCancel` / `canRetry`、`toneForTaskStatus` / `taskStatusLabelKey` / `taskTypeLabelKey`、`translateError`、`useToastStore`。
- Produces:
  - `interface TaskListFilters { status?: TaskStatus; type?: TaskType; library_id?: number; page: number; page_size: number }`；
  - `parseTaskFilters(query: LocationQuery): TaskListFilters`；
  - `taskFilterQuery(filters: TaskListFilters): LocationQueryRaw`；
  - 路由 `{ name: "tasks", path: "/tasks", meta: { titleKey: "nav.tasks" } }`；
  - `navSections` 工作分组追加任务中心（`ListTodo` 图标，`path: "/tasks"`）。

- [ ] **Step 1: 写失败的筛选与页面测试**

`task-filters.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { parseTaskFilters, taskFilterQuery } from "@/lib/task-filters";

describe("task filters", () => {
  it("parses and validates URL state", () => {
    expect(
      parseTaskFilters({ status: "failed", type: "scan", library_id: "3", page: "2", page_size: "100" }),
    ).toEqual({ status: "failed", type: "scan", library_id: 3, page: 2, page_size: 100 });
  });

  it("falls back for invalid values", () => {
    expect(parseTaskFilters({ status: "nope", type: "nope", library_id: "-1", page: "0", page_size: "999" })).toEqual({
      page: 1,
      page_size: 50,
    });
  });

  it("omits defaults and keeps non-default page state", () => {
    expect(taskFilterQuery({ page: 1, page_size: 50 })).toEqual({});
    expect(taskFilterQuery({ status: "failed", page: 2, page_size: 100 })).toEqual({
      status: "failed",
      page: 2,
      page_size: 100,
    });
  });
});
```

`tasks-page.spec.ts`：
- mock `@/api/tasks`（`listTasks`、`cancelTask`、`retryTask`、`getTask`、`listTaskLogs`）与 `@/api/libraries`（`listLibraries`）。
- 初始路由 `/tasks?status=failed&page=2&page_size=100`：断言 `listTasks` 以 `{ status:"failed", page:2, page_size:100 }` 调用；渲染任务行、类型/状态/进度/错误摘要。
- 修改状态筛选为“扫描”类型 → `router.replace` 后 URL 含 `type=scan`，且 `page` 重置为 1。
- 分页“下一页” → URL `page=3`；`page_size` 改为 200 → URL `page=1&page_size=200`。
- `pending` 任务行有“取消任务”，点击调用 `cancelTask`、toast、失效 `tasksRoot`；`succeeded` 行没有取消/重试。
- `failed` 行有“重试”，点击调用 `retryTask`；返回的新任务被写入 `tasksRoot` 缓存（或至少触发失效）。
- 点击“详情”打开 `TaskDrawer`，`taskId` 正确。
- `listTasks` 返回空 → 空状态标题/说明；拒绝 → `ErrorState` + 重试。
- 任务 `library_id` 对应媒体库名称；找不到时显示 `—`。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/task-filters.spec.ts tests/component/tasks-page.spec.ts tests/unit/router-guards.spec.ts`
Expected: FAIL，缺少页面/路由/筛选模块。

- [ ] **Step 3: 实现 `src/lib/task-filters.ts`**

要求：
- `parseTaskFilters` 用 `TASK_STATUSES.includes` / `TASK_TYPES.includes` 校验；`library_id` 必须是正整数；`page` 正整数否则 1；`page_size` ∈ {50,100,200} 否则 50。
- `taskFilterQuery` 跳过 `undefined`；`page === 1` 与 `page_size === 50` 省略。返回 `LocationQueryRaw`。

- [ ] **Step 4: 实现 `src/pages/TasksPage.vue`**

要求：
- 页头：`task.title` / `task.description`；右侧“刷新”按钮（`queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot })`）。
- 筛选条：状态、类型、媒体库三个原生 `select`（首个选项 `task.filters.all`），每页条数 `50/100/200`。变更时 `router.replace({ query: taskFilterQuery({ ...filters, ...patch, page: patch.page ?? 1 }) })`；媒体库选项来自 `listLibraries`，失败时只保留“全部”，不阻断任务列表。
- 查询：`useQuery({ queryKey: computed(() => queryKeys.tasks(filters)), queryFn: () => listTasks(filters), retry: 1, staleTime: 5_000 })`；`filters` 从 `route.query` 派生（`parseTaskFilters`）。
- 表格列：ID（`#`，等宽）、类型、媒体库、状态、进度（`TaskProgress`）、错误摘要（`error_message`，截断但 `title` 含全文）、创建时间（`RelativeTime`）、操作。
- 操作：`canCancel` → “取消任务”；`canRetry` → “重试”；始终有“详情”。取消/重试用 `useMutation`，提交中对应按钮 `loading`，成功 toast（`task.cancelled` / `task.retried`）并失效 `tasksRoot`；失败 `translateError` 显示在页面级 `role="alert"`。`planIdForTask` 存在时不显示“查看计划”（阶段 4）。
- 分页：总数 0 时隐藏；显示 `task.total`、`task.pagination`，上一页/下一页按钮；页码来自 URL。
- 空状态：`task.emptyTitle` / `task.emptyBody`，动作“返回媒体库”（链接 `/libraries`）。
- 加载：表头保留，3–5 行骨架。
- 错误：`ErrorState` + 重试。
- 表格外层 `.table-wrap { overflow-x: auto; }`；页面本身不得横向溢出。
- 点击“详情”设置 `drawerTaskId` 并打开 `TaskDrawer`；`@retried` 后保持抽屉关闭或切换到新任务，至少失效列表。

- [ ] **Step 5: 路由与导航**

- `router/index.ts` 在 AppShell children 中、`libraries` 之前加入 `tasks` 路由。
- `navigation.ts` 的 `nav.work` 分组追加 `{ name:"tasks", labelKey:"nav.tasks", icon: ListTodo, path:"/tasks", badge:"tasks" }`（`NavItem` 增加可选 `badge?: "tasks"`）。
- 不添加审核 / 执行计划导航项（阶段 3–4）。

- [ ] **Step 6: 更新路由守卫测试**

在 `router-guards.spec.ts` 中：
- 未登录 `it.each([...])` 加入 `"/tasks"`；
- 已登录可进入 `/tasks`；
- `router.resolve("/tasks").meta.titleKey === "nav.tasks"`。

- [ ] **Step 7: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/task-filters.spec.ts tests/component/tasks-page.spec.ts tests/unit/router-guards.spec.ts && pnpm typecheck && pnpm lint && pnpm format:check`
Expected: PASS。

- [ ] **Step 8: 提交**

```bash
git add frontend/src/lib/task-filters.ts frontend/src/pages/TasksPage.vue frontend/src/router/index.ts frontend/src/navigation.ts frontend/tests/unit/task-filters.spec.ts frontend/tests/component/tasks-page.spec.ts frontend/tests/unit/router-guards.spec.ts
git commit -m "feat(frontend): add task center page and route

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7：扫描入口（媒体库详情）

**Files:**
- Create: `frontend/src/components/libraries/ScanDialog.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`
- Test: `frontend/tests/component/scan-dialog.spec.ts`
- Modify: `frontend/tests/component/library-detail-page.spec.ts`

**Interfaces:**
- Consumes: `Drawer`、`SegmentedControl`、`AppInput`、`Field`、`AppButton`、`Banner`、`ReadOnlyBadge`（可选）、`scanLibrary`、`translateError`、`useToastStore`、`queryKeys`。
- Produces: `ScanDialog` props `{ open: boolean; library: Library }`；emits `update:open`, `started(task: Task)`。

- [ ] **Step 1: 写失败测试**

`scan-dialog.spec.ts`：
- 默认 `incremental`：提交调用 `scanLibrary(library.id, { full: false })`，不包含 `path`；emit `started`；关闭抽屉；toast `library.scanStarted`。
- 选择 `full`：调用 `{ full: true }`。
- 选择 `subpath`，输入 `/srv/media/tv/sub`：调用 `{ full: false, path: "/srv/media/tv/sub" }`。
- 子目录为空 → 显示 `validation.pathRequired`，不调用；非 `/` 开头 → `validation.pathAbsolute`；含 `..` / 反斜杠 / NUL → `validation.pathIllegal`。
- 后端 `AppError(40401, "媒体库不存在", 404)` → 显示“媒体库不存在”，不 emit。
- 只读媒体库（`effective_writable=false`）仍可提交，并显示 `library.scanReadOnlyNote`。

`library-detail-page.spec.ts` 追加：
- 点击 `data-testid="library-scan"` 打开 `ScanDialog`，传入当前 library。
- 子组件 emit `started(task)` 后，`tasksRoot` 被失效，dialog 关闭。
- 阶段 1 的编辑/删除断言保持不变。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/scan-dialog.spec.ts tests/component/library-detail-page.spec.ts`
Expected: FAIL，缺少 ScanDialog / 扫描按钮。

- [ ] **Step 3: 实现 `ScanDialog.vue`**

要求：
- 使用 `Drawer`，标题 `library.scanTitle`，描述 `library.scanDescription`；`Banner tone="info"` 常驻说明扫描不写入。
- 扫描方式用 `SegmentedControl`（`name="scan-mode"`），选项：`incremental` / `full` / `subpath`，默认 `incremental`；每项下方用 `Field` hint 展示对应说明。
- `subpath` 时显示等宽 `AppInput`，`Field` 外层带 `data-testid="scan-path"`（测试用 `getByTestId("scan-path").locator("input")`）；实时校验：必填、以 `/` 开头、不能含 `..`、反斜杠、NUL。复用 `validation.*` 文案。
- 只读库显示 `library.scanReadOnlyNote`（`Banner tone="warning"`），不阻止提交。
- 提交 payload：`incremental` → `{ full: false }`；`full` → `{ full: true }`；`subpath` → `{ full: false, path }`。
- 提交中按钮 `loading`、禁用；成功：toast `library.scanStarted`，emit `started(task)`，emit `update:open(false)`；失败：`translateError` 在表单顶部 `role="alert"`，保留抽屉。
- 订阅打开时重置为 `incremental` 并清空错误；`library` 变化时不保留旧值。

- [ ] **Step 4: 修改 `LibraryDetailPage.vue`**

要求：
- 页头动作区第一个按钮为“开始扫描”（`data-testid="library-scan"`，primary），打开 `ScanDialog`；阶段 1 的编辑 / 删除保持。
- `started` 处理：关闭 dialog，`queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot })`，并失效 `queryKeys.library(id)` 与 `queryKeys.libraries`（扫描会更新统计）；不跳转页面。
- 只读库不显示执行 / 撤销按钮（本阶段本来也没有）。
- 保留阶段 1 的最近任务/计划与只读提示。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/scan-dialog.spec.ts tests/component/library-detail-page.spec.ts && pnpm typecheck && pnpm lint && pnpm format:check`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/components/libraries/ScanDialog.vue frontend/src/pages/LibraryDetailPage.vue frontend/tests/component/scan-dialog.spec.ts frontend/tests/component/library-detail-page.spec.ts
git commit -m "feat(frontend): add library scan entry

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 8：真实仪表盘（工作队列 + 媒体库书架）

**Files:**
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/tests/component/dashboard-page.spec.ts`

**Interfaces:**
- Consumes: `listLibraries`、`listSources`、`listTasks`、`listPlanSummaries`、`queryKeys`、`PathText`、`ReadOnlyBadge`、`RelativeTime`、`StatusBadge`、`TaskProgress`、`ScanDialog`、`TaskDrawer`、`EmptyState`、`ErrorState`、`formatCount`、`mediaTypeLabelKey`、`taskTypeLabelKey`、`taskStatusLabelKey`、`toneForTaskStatus`、`canCancel` / `canRetry`（仅用于任务行动作）。
- Produces: 页面组件；无新增公共接口。

- [ ] **Step 1: 写失败的仪表盘测试**

测试 mock 四个 API 模块，使用 QueryClient / Pinia / Router（路由含 `/`, `/libraries`, `/libraries/:id`, `/sources`）。用例：
- 工作队列数字：待审核（sum `stats.review_pending`）、草稿计划（`total`）、运行中（`total`）、失败（`total`），均用 `formatCount`。
- 队列顺序：失败任务 → 待审核（每库一行）→ 草稿计划 → 运行中；最多 5 行；每行有动作。
- 失败任务行点击“查看任务”打开 `TaskDrawer`，`taskId` 正确；运行中任务行同样。
- 待审核行“查看媒体库”路由到 `/libraries/:id`；草稿计划行也路由到对应媒体库（`plan.library_id` 存在时）。
- 媒体库书架：名称、源端点名、`PathText` 根路径、`libraryMeta` 统计、只读徽标与原因、上次扫描；只读库的“开始扫描”仍可用。
- 书架“开始扫描”打开 `ScanDialog`（传当前库）；提交后 `scanLibrary` 调用、`tasksRoot` 失效。
- 无库且无源 → `dashboard.noSourcesTitle` 与链接 `/sources`；有源无库 → `dashboard.noLibrariesTitle` 与链接 `/libraries/new`。
- 队列为空 → `dashboard.queueEmpty`。
- `listLibraries` 失败 → `ErrorState`；仅任务/计划失败 → 队列区域显示 `dashboard.queueLoadError`，书架仍渲染。
- 页面不再出现“阶段 0”。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/dashboard-page.spec.ts`
Expected: FAIL，仍是阶段 0 占位。

- [ ] **Step 3: 实现 `DashboardPage.vue`**

要求：
- 查询：
  - `queryKeys.libraries` / `listLibraries`；
  - `queryKeys.sources` / `listSources`；
  - `queryKeys.tasks({ status: "running", page_size: 5 })` / `listTasks({ status: "running", page_size: 5 })`；
  - `queryKeys.tasks({ status: "failed", page_size: 5 })` / `listTasks({ status: "failed", page_size: 5 })`；
  - `queryKeys.plans({ status: "draft", page_size: 5 })` / `listPlanSummaries({ status: "draft", page_size: 5 })`。
- 工作队列（`dashboard.workQueue`）：
  - 顶部计数行：待审核 / 草稿计划 / 运行中 / 失败，数字使用 `formatCount`；加载中显示骨架，不显示 0。
  - 行类型与顺序：失败任务 → 待审核库 → 草稿计划 → 运行中任务；最多 5 行。
  - 失败任务行：`dashboard.taskFailedRow`（`id`、类型标签），副文本 `error_message`，动作“查看任务”打开 `TaskDrawer`。
  - 待审核行：`dashboard.reviewPendingRow`（库名、数量），动作“查看媒体库”。
  - 草稿计划行：`dashboard.draftPlanRow`（`plan.id`），动作“查看媒体库”（按 `plan.library_id`；找不到时显示 `—` 且无动作）。
  - 运行中任务行：`dashboard.taskRunningRow`，附 `TaskProgress`（紧凑），动作“查看任务”。
  - 空：`dashboard.queueEmpty`。队列查询失败：`dashboard.queueLoadError`（`role="alert"`），不阻断书架。
  - 不使用卡片网格；使用表格/账本行与 1px 边框。
- 媒体库书架（`dashboard.libraries`）：
  - 每个库一行：2px 媒体类型色条（tv 琥珀 / anime 青 / movie 绿）、名称、`mediaType` 标签、源端点名、`PathText` 根路径、`ReadOnlyBadge`、`RelativeTime` 上次扫描、`libraryMeta` 统计（`formatCount`）。
  - 动作：“开始扫描”（打开 `ScanDialog`）与“查看媒体库”（路由 `/libraries/:id`）。不显示审核 / 生成计划 / 执行按钮。
  - 无库且无源：`EmptyState` + 链接 `/sources`；有源无库：`EmptyState` + 链接 `/libraries/new`。
- 页面头部：`dashboard.title`；不显示阶段提示。
- 挂载 `ScanDialog` 与 `TaskDrawer`；扫描启动后失效 `tasksRoot`、`libraries`、`library(id)`。
- 页面级错误：`listLibraries` 失败用 `ErrorState`；其余查询失败局部降级。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/dashboard-page.spec.ts && pnpm typecheck && pnpm lint && pnpm format:check`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/pages/DashboardPage.vue frontend/tests/component/dashboard-page.spec.ts
git commit -m "feat(frontend): add real dashboard work queue and shelf

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 9：全局活动条、导航计数与 AppShell 事件流

**Files:**
- Modify: `frontend/src/components/shell/ActivityPill.vue`
- Modify: `frontend/src/components/shell/SidebarNav.vue`
- Modify: `frontend/src/components/shell/AppShell.vue`
- Modify: `frontend/tests/component/app-shell.spec.ts`
- Test: `frontend/tests/component/activity-pill.spec.ts`

**Interfaces:**
- Consumes: `useTaskActivity`、`useActivityStore`、`useTaskEvents`、`TaskDrawer`、`taskTypeLabelKey`、`progressPercent`、`formatCount`。
- Produces:
  - `ActivityPill` 无 props；`data-testid="activity-pill"`；点击打开 `TaskDrawer`；
  - `SidebarNav` 对 `item.badge === "tasks"` 渲染计数徽标；
  - `AppShell` 在 setup 中调用 `useTaskEvents()`。

- [ ] **Step 1: 写失败的活动条与导航测试**

`activity-pill.spec.ts`（mock `@/api/tasks`）：
- 无任务、连接 idle → “空闲”，`data-tone="muted"`。
- 运行中 2 个、最高 72% → “2 个任务运行中，最高 72%”，`data-tone="info"`。
- 运行中 1 个 + 失败 1 个 → “1 个任务运行中，1 个失败”，`data-tone="danger"`。
- 只有失败 1 个 → “1 个任务失败”，`data-tone="danger"`。
- `activity.connection = "offline"`（通过 store `markOffline()`）→ “离线，正在重连”，即使有运行中任务；`data-tone="danger"`。
- 点击且存在当前任务 → `TaskDrawer` 出现，`taskId` 为当前任务（运行中优先，否则失败）。

`app-shell.spec.ts` 修改/追加：
- 挂载时提供 `QueryClient`，mock `@/api/tasks` 的 `listTasks` 返回空；现有“空闲”断言保留。
- 导航包含“工作 / 仪表盘 / 任务中心”，`/tasks` 时任务中心有 `aria-current="page"`。
- 任务计数徽标：mock running total 3 → 徽标显示 `3`，`data-tone="info"`；failed total 2 时 priority 显示 `2`，`data-tone="danger"`。
- `AppShell` 挂载时调用 `useTaskEvents`（可 spy 或通过 stub EventSource 断言 `EventSource` 被构造一次）；卸载后 `close()` 被调用。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/activity-pill.spec.ts tests/component/app-shell.spec.ts`
Expected: FAIL，活动条仍写死“空闲”。

- [ ] **Step 3: 实现 `ActivityPill.vue`**

要求：
- `useTaskActivity()` 获取 `runningTasks`、`runningCount`、`failedCount`、`currentTask`；`useActivityStore()` 获取 `connection`。
- `summary` computed：
  - `connection === "offline"` → `{ key: "activity.offline", tone: "danger" }`；
  - `runningCount > 0 && failedCount > 0` → `activity.runningAndFailed`，tone danger；
  - `runningCount > 0` → 有最高进度时 `activity.runningProgress`（`percent` 用 `progressPercent`），否则 `activity.running`，tone info；
  - `failedCount > 0` → `activity.failed`，tone danger；
  - 否则 `activity.idle`，tone muted。
- 按钮 `data-testid="activity-pill"`、`:data-tone`、`:aria-label` 等于文本（或 `activity.openTask` 作为额外描述）；`aria-live="polite"` 包住文本；无任务时 `disabled`。
- 点击：`drawerTaskId = currentTask.id`；渲染 `<TaskDrawer :open="drawerTaskId !== null" :task-id="drawerTaskId" @update:open="onDrawerOpen" />`。
- 保留现有尺寸/边框风格；`data-tone` 控制圆点与文字颜色；离线时文字仍可读。

- [ ] **Step 4: 实现 `SidebarNav` 计数**

要求：
- `NavItem` 在 `navigation.ts` 已有 `badge?: "tasks"`。
- `SidebarNav` 调用 `useTaskActivity()`；对 `item.badge === "tasks"` 计算 `badgeCount = failedCount > 0 ? failedCount : runningCount`、`badgeTone = failedCount > 0 ? "danger" : "info"`。
- 渲染 `<span v-if="badgeCount > 0" class="sidebar__badge" :data-tone="badgeTone" :aria-label="t('activity.badge', { count: badgeCount })">{{ badgeCount > 99 ? "99+" : badgeCount }}</span>`。
- 折叠/移动端仍显示徽标（可只显示数字），不破坏现有布局。

- [ ] **Step 5: 在 `AppShell.vue` 启用事件流**

- setup 中调用 `useTaskEvents()`；不要重复在 TopStrip / ActivityPill 启动。
- 保留 `ToastHost`、skip link、landmarks。

- [ ] **Step 6: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/activity-pill.spec.ts tests/component/app-shell.spec.ts && pnpm typecheck && pnpm lint && pnpm format:check`
Expected: PASS。

- [ ] **Step 7: 提交**

```bash
git add frontend/src/components/shell frontend/tests/component/activity-pill.spec.ts frontend/tests/component/app-shell.spec.ts
git commit -m "feat(frontend): wire global activity pill and nav counts

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 10：E2E 扩展、README 与阶段门禁

**Files:**
- Modify: `frontend/tests/e2e/assets.spec.ts`
- Modify: `frontend/README.md`

**Interfaces:**
- Consumes: 全部阶段 2 页面与 API；阶段 1 的 `prepare.mjs` 与 `mock-openlist.mjs`。
- Produces: `pnpm e2e` 覆盖扫描 / 任务中心 / 操作记录 / SSE 断线提示 / 375px 任务页。

- [ ] **Step 1: 扩展 E2E 流程**

在 `assets.spec.ts` 现有步骤 8（引用删除保护）之后、步骤 9（375px）之前加入：

```ts
// 10. Scan the library from its detail page; the task ends in the task center.
await page.goto("/libraries");
await libraryRow(page, "E2E 剧集库").getByRole("button", { name: "概览" }).click();
await page.waitForURL(/\/libraries\/\d+$/);
await page.getByTestId("library-scan").click();
const scanDialog = page.getByRole("dialog");
await expect(scanDialog.getByText("增量扫描")).toBeVisible();
await scanDialog.getByRole("button", { name: "开始扫描" }).click();
await expect(page.getByText("扫描任务已创建")).toBeVisible();

await page.goto("/tasks");
const scanRow = page.locator('[data-testid^="task-row-"]').filter({ hasText: "扫描" }).first();
await expect(scanRow).toBeVisible();
await expect(scanRow.getByText("已完成")).toBeVisible({ timeout: 30_000 });
await scanRow.getByRole("button", { name: "详情" }).click();
const taskDrawer = page.getByRole("dialog");
await expect(taskDrawer.getByText("操作记录")).toBeVisible();
await expect(taskDrawer.getByText("任务结束: succeeded")).toBeVisible();
await taskDrawer.getByLabel("关闭").click();
await expect(taskDrawer).toBeHidden();

// 11. SSE failure shows the offline pill; reconnect returns to idle.
await page.route("**/api/v1/events", (route) => route.abort());
await page.reload();
await expect(page.getByTestId("activity-pill")).toContainText("离线，正在重连", { timeout: 15_000 });
await page.unroute("**/api/v1/events");
await expect(page.getByTestId("activity-pill")).toContainText("空闲", { timeout: 30_000 });
```

在现有 375px 步骤中追加：

```ts
await page.goto("/tasks");
expect(
  await page.evaluate(
    () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
  ),
).toBe(true);
await expect(page.locator('[data-testid^="task-row-"]').first().getByRole("button", { name: "详情" })).toBeVisible();
```

要求：
- 任务行使用 `data-testid="task-row-{id}"`；任务中心“详情”按钮有可访问名称“详情”。
- 扫描完成后 `GET /libraries/:id` 的 `stats` 更新，任务中心显示“已完成”。
- 不访问真实 TMDB / Bangumi；只扫描本地媒体目录。
- 若扫描任务在页面加载前已完成，断言仍成立（等待“已完成”）。
- SSE 断线测试在重新加载后 EventSource 失败 → 离线；取消路由拦截后浏览器自动重连 → 空闲（最多 30 秒）。

- [ ] **Step 2: 运行 E2E 确认失败（实现前）**

Run: `cd frontend && pnpm e2e`
Expected: 阶段 2 步骤 FAIL（扫描按钮 / 任务页 / 活动条尚未满足流程）。阶段 1 步骤应继续通过。

- [ ] **Step 3: 更新 `frontend/README.md`**

- 标题与首段改为“前端（阶段 2）”。
- 新增阶段 2 描述：扫描入口、任务中心、SSE 实时进度、断线轮询回退、全局活动条、仪表盘工作队列与媒体库书架。
- E2E 流程描述追加扫描、任务中心、操作记录、SSE 断线与 375px 任务页。
- “阶段 0–2 范围”与“后续阶段”更新：阶段 3 审核、阶段 4 计划、阶段 5 设置与收尾。

- [ ] **Step 4: 运行完整质量门禁**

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
pnpm e2e
```

Expected: 全部以 0 退出；覆盖率不低于阈值；入口 JS < 250KB；OpenAPI drift 0；E2E 通过。

- [ ] **Step 5: 提交**

```bash
git add frontend/tests/e2e/assets.spec.ts frontend/README.md
git commit -m "test(frontend): extend e2e for scan and tasks

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## 完成定义

阶段 2 完成时，以下全部成立：

- [ ] 媒体库详情提供“开始扫描”，支持增量 / 全量 / 子目录三种方式；子目录校验落在字段下方；只读库仍可扫描。
- [ ] `/tasks` 任务中心支持状态 / 类型 / 媒体库筛选、50/100/200 分页、URL 状态恢复、取消与重试；取消/重试仅对后端允许的状态出现。
- [ ] 任务详情抽屉显示类型、状态、时间、耗时、参数、计数、结果、错误与操作记录；任务结束时操作记录可刷新。
- [ ] SSE 实时更新任务进度；断线或 15 秒无 heartbeat 时活动条显示离线并启动 5 秒轮询；恢复后停止轮询；`document.hidden` 时暂停轮询。
- [ ] 全局活动条显示空闲 / 运行中（含最高进度）/ 失败 / 离线；点击打开当前任务抽屉；导航任务中心显示运行中或失败计数。
- [ ] 仪表盘展示工作队列（失败任务 → 待审核 → 草稿计划 → 运行中）与媒体库书架（统计、只读、上次扫描、开始扫描）；无库 / 无源 / 空队列均有诚实空状态；不显示审核 / 计划 / 执行的假按钮。
- [ ] 所有文案走 i18n；不使用颜色作为唯一状态信号；进度条具备 `role="progressbar"` 与 aria 数值。
- [ ] `pnpm typecheck`、`pnpm lint`、`pnpm format:check`、`pnpm test:coverage`、`pnpm build`、`pnpm check:bundle`、`pnpm check:openapi`、`pnpm e2e` 全部通过。
- [ ] E2E 覆盖扫描 → 任务中心 → 详情与操作记录、SSE 断线提示与恢复、375px 任务页无横向滚动。

## 后续计划（本计划不实现）

- 阶段 3：审核工作台、候选搜索、锁定 / 清除 / 刮削、剧集文件列表、键盘与移动端列表/详情切换。
- 阶段 4：执行计划列表 / 账本、确认 / 执行 / 撤销、计划任务详情跳转与结果摘要。
- 阶段 5：设置页、排除规则 / 模板编辑器、危险区、完整 axe 扫描、视觉基线与性能收尾。
