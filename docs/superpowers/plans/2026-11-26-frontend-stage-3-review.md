# 前端阶段 3：审核工作台 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付阶段 3 的审核闭环：三栏审核工作台、队列筛选与计数、候选搜索与手动 ID 锁定、锁定 / 清除 / 刮削、剧集文件列表、`J/K/Enter/L/S` 键盘操作、移动端队列 / 详情切换，以及前端串行的批量「锁定并刮削」和整库自动匹配。

**Architecture:** 在阶段 0–2 的 Vue Router、TanStack Query、Pinia 与 openapi-fetch 上继续扩展。所有剧集、候选与文件数据走 Query；SSE 事件只更新或失效 Query 缓存，批量队列只是前端串行调用现有单剧接口，不伪造后端批量能力。审核筛选、当前剧集与分页写入 URL；页面本地状态只保存移动端面板、候选搜索草稿与批量队列的临时状态。

**Tech Stack:** 沿用阶段 0–2：Vue 3.5.46 / Vue Router 5.5.1 / Pinia 4.1.0 / @tanstack/vue-query 5.108.4 / openapi-fetch 0.17.0 / vue-i18n 11.4.23 / Zod 4.6.7 / Reka UI 2.11.0 / Lucide / Vite 8.3.8 / TypeScript 5.9.3 / Vitest 5.1.1 / Playwright 1.65.1。阶段 3 不新增运行时依赖。

**Spec:** [`docs/frontend-design.md`](../../frontend-design.md) §5.7（审核工作台）、§5.6（入口）、§7.5（Query 失效）、§8.3–§8.5（只读、键盘、批量边界）、§9.1–§9.2（响应式与可访问性）、§10（工程与测试）。后端契约以 `backend/app/api/v1/series.py` 与生成的 `frontend/src/api/schema.d.ts` 为准。

---

## 全局约束

- 同源部署；`credentials: "same-origin"`；CSRF Token 只在内存，写请求由阶段 0 的客户端中间件注入。
- 所有服务端数据用 TanStack Query；SSE 事件不得直接改写 Pinia 列表，只更新 Query 缓存或使其失效。
- 所有用户可见文案走 `vue-i18n` 的 `zh-CN` key；术语按 `GLOSSARY.md`：剧集、媒体库、匹配、锁定、刮削、解析、候选。后端返回的 `message` / `error_message` 作为数据原样展示，不翻译。
- 复用阶段 0–2 的 token 与基础组件；不使用大圆角卡片、渐变、投影。状态不能只靠颜色表达。
- URL 是审核筛选与当前剧集的唯一事实来源：`state`、`q`、`series`、`page`、`page_size`。刷新、前进 / 后退必须恢复同一视图；切换筛选或搜索时重置 `page` 并清除 `series`。
- 候选搜索必须由用户显式触发，首次进入不自动请求；同一查询 30 秒内复用缓存；切换剧集时取消上一请求（`AbortSignal`）。候选请求失败时保留已有候选，不清空。
- 后端没有批量刮削 / 批量锁定接口。批量操作是前端串行队列：最多 20 项，逐项 `PATCH /series/{id}/match` 再 `POST /series/{id}/scrape`；「停止」只停止尚未提交的后续项，不取消已提交的请求。
- 只读媒体库仍允许审核、锁定、清除、刮削与生成计划；阶段 3 不提供执行 / 撤销入口。只读原因来自 `LibraryOut.effective_writable` / `read_only_reason`。
- 不伪造能力：不显示生成计划按钮（阶段 4）、不显示执行 / 撤销、不显示通知中不存在的后端接口；文件列表只展示 `GET /series/{id}/files` 的真实行。
- 测试：Vitest + Vue Test Utils 覆盖单元 / 组件；Playwright 扩展阶段 1–2 的 E2E。覆盖率沿用阶段 0 阈值（行 / 函数 ≥ 80%，分支 ≥ 70%，语句 ≥ 80%）。
- 入口 JS gzip < 250KB；审核工作台是独立路由 chunk，目标 < 80KB gzip。
- 质量门禁顺序固定：`pnpm typecheck` → `pnpm lint` → `pnpm format:check` → `pnpm test:coverage` → `pnpm build` → `pnpm check:bundle` → `pnpm e2e`。

## Review Focus

以下五类是 spec 暗示、但最容易在阶段 3 做错或漏测的输入；每条都在对应任务的测试里钉住。

1. **残缺元数据**：剧集可能没有标题、年份、海报、置信度、季 / 集或文件；候选可能缺原名、年份、海报、评分。界面必须显示「—」或诚实空状态，不能崩溃、不能显示 `null`、不能伪造 0。测试在 Task 1、Task 4、Task 5、Task 6。
2. **元数据源失败**：候选搜索可能返回空、429、42201 或网络错误；手动 ID 可能被后端 404 / 422 拒绝。错误必须显示业务码与下一步，且保留上一次候选，不清空列表。测试在 Task 5、Task 9。
3. **锁定与刮削的部分失败**：`PATCH match` 成功而 `POST scrape` 失败时，锁定必须保留并提示刮削失败；批量队列中一项失败不能中止后续项；「停止」不能取消已提交的请求。测试在 Task 3、Task 9、Task 10。
4. **URL 与选中态**：刷新 / 后退必须恢复 `state/q/series/page/page_size`；切换筛选或搜索要重置页码和当前剧集；选中剧集不能丢失筛选与分页；移动端返回队列不能丢查询条件。测试在 Task 2、Task 8。
5. **键盘与非法动作**：输入框、下拉框、可编辑元素或弹窗中按 `J/K/L/S` 不能触发页面动作；没有候选时 `L` 不能发出请求；未匹配时 `S` 不能刮削；已锁定的剧集不能被忽略；只读库仍可审核与刮削。测试在 Task 2、Task 7、Task 9、Task 10。

## 阶段 3 切片（实现调用）

- **包含**：剧集 / 候选 / 文件 schema、API 与 Query keys；审核筛选与 URL 解析；置信度、状态、排序与键盘规则；批量串行队列；审核队列、详情、候选、文件组件；`/review` 与 `/libraries/:id/review`；导航审核入口与待审核计数；仪表盘 / 媒体库详情的审核入口；整库自动匹配；E2E、README 与质量门禁。
- **不包含**：媒体库详情的「剧集」标签页（设计 §5.6，留到后续阶段）；生成执行计划、计划详情、执行与撤销（阶段 4）；设置页、命令面板（⌘K）、axe 全量扫描与视觉基线（阶段 5）；后端批量刮削 / 批量匹配接口；批量队列中的逐剧候选选择（批量只处理已有 `provider + provider_subject_id` 的剧集）。
- **补充（后端已支持、为保持状态可达）**：「已忽略」作为第五个队列筛选，详情提供忽略 / 取消忽略。设计 §5.7 只列四个筛选，但 §5.6 与后端 `POST/DELETE /series/{id}/ignore` 已存在；不提供该入口会让已忽略剧集在界面中不可达。已锁定的剧集不能忽略（后端 40901），前端禁用并说明。
- **诚实降级**：详情栏不显示「生成执行计划」按钮（阶段 4 才有计划页面）；候选搜索空状态提示可手动输入 ID；整库自动匹配以任务返回，不伪装成同步完成。

## 文件结构

```text
frontend/
├── src/
│   ├── api/
│   │   ├── query-keys.ts             # 审核列表 / 详情 / 文件 / 候选 / 计数 key
│   │   └── series.ts                 # 剧集、候选、匹配、刮削、整库匹配
│   ├── components/
│   │   ├── base/
│   │   │   ├── AppInput.vue          # 暴露 focus() 给 `/` 快捷键
│   │   │   └── Drawer.vue            # 新增 placement="right" | "bottom" | "auto"
│   │   └── media/
│   │       ├── CandidateCard.vue
│   │       ├── CandidatePanel.vue
│   │       ├── ConfidenceMeter.vue
│   │       ├── FileTable.vue
│   │       ├── MatchStatePill.vue
│   │       ├── PosterFrame.vue
│   │       ├── ReviewBatchStrip.vue
│   │       ├── ReviewQueue.vue
│   │       ├── ReviewStateFilter.vue
│   │       ├── SeasonBlock.vue
│   │       ├── SeriesDetailPanel.vue
│   │       └── SeriesRow.vue
│   ├── composables/
│   │   ├── useMediaQuery.ts
│   │   └── useReviewBatch.ts
│   ├── domain/
│   │   └── series.ts                 # Series / Season / Episode / MediaFile / Candidate
│   ├── lib/
│   │   ├── format.ts                 # 置信度、文件大小
│   │   ├── labels.ts                 # 剧集状态、置信度、解析 / 索引状态
│   │   ├── review.ts                 # 排序、键盘选择、集号
│   │   ├── review-entry.ts           # 上次审核媒体库
│   │   └── review-filters.ts         # URL <-> 审核筛选
│   ├── i18n/zh-CN.json               # review / seriesState / confidence / parseState / indexState
│   ├── navigation.ts                 # 审核入口与审核计数
│   ├── pages/
│   │   ├── ReviewEntryPage.vue
│   │   ├── ReviewPage.vue
│   │   ├── DashboardPage.vue         # 去审核入口
│   │   └── LibraryDetailPage.vue     # 审核入口
│   ├── router/index.ts               # /review 与 /libraries/:id/review
│   └── components/shell/SidebarNav.vue # 审核计数
└── tests/
    ├── component/
    │   ├── app-shell.spec.ts         # 改：导航审核计数
    │   ├── candidate-panel.spec.ts
    │   ├── confidence-meter.spec.ts
    │   ├── dashboard-page.spec.ts    # 改：去审核
    │   ├── file-table.spec.ts
    │   ├── library-detail-page.spec.ts # 改：审核入口
    │   ├── review-batch-strip.spec.ts
    │   ├── review-page.spec.ts
    │   ├── review-queue.spec.ts
    │   ├── season-block.spec.ts
    │   ├── series-detail-panel.spec.ts
    │   └── series-row.spec.ts
    ├── e2e/
    │   ├── assets.spec.ts            # 扩展阶段 3 流程
    │   ├── mock-tmdb.mjs             # 新增：本地 TMDB mock
    │   └── prepare.mjs               # 新增两个剧集目录
    ├── unit/
    │   ├── api-query-keys.spec.ts    # 改
    │   ├── api-series.spec.ts
    │   ├── domain-series.spec.ts
    │   ├── format.spec.ts            # 改
    │   ├── i18n-stage3.spec.ts
    │   ├── labels.spec.ts            # 改
    │   ├── review-batch.spec.ts
    │   ├── review-entry.spec.ts
    │   ├── review-filters.spec.ts
    │   └── review-helpers.spec.ts
    └── setup.ts                      # 改：matchMedia 可配置宽度
```

---

### Task 1：剧集领域 schema、API 模块、Query keys、标签与文案

**Files:**
- Create: `frontend/src/domain/series.ts`
- Create: `frontend/src/api/series.ts`
- Modify: `frontend/src/api/query-keys.ts`
- Modify: `frontend/src/lib/labels.ts`
- Modify: `frontend/src/lib/format.ts`
- Modify: `frontend/src/i18n/zh-CN.json`
- Test: `frontend/tests/unit/domain-series.spec.ts`
- Test: `frontend/tests/unit/api-series.spec.ts`
- Modify: `frontend/tests/unit/api-query-keys.spec.ts`
- Test: `frontend/tests/unit/i18n-stage3.spec.ts`
- Modify: `frontend/tests/unit/labels.spec.ts`
- Modify: `frontend/tests/unit/format.spec.ts`

**Interfaces:**
- Consumes: 生成的 `components["schemas"]["SeriesOut"]`、`CandidateOut`、`MediaFileOut`、`MatchRequest`、`ScrapeRequest`；阶段 0 的 `request` / `parseResponse` / `pagedSchema`；`mediaTypeSchema` / `providerSchema`。
- Produces:
  - `seriesStateSchema`、`episodeSchema`、`seasonSchema`、`seriesSchema`、`mediaFileSchema`、`candidateSchema`、`seriesPageSchema`；
  - `type SeriesState`、`type Episode`、`type Season`、`type Series`、`type MediaFile`、`type Candidate`；
  - `SERIES_STATES`（供 URL 校验）；
  - `interface SeriesFilters { state?: SeriesState; q?: string; page?: number; page_size?: number }`；
  - `interface CandidateParams { query?: string; provider?: Provider }`；
  - `interface RequestOptions { signal?: AbortSignal }`；
  - `listSeries(libraryId: number, filters?: SeriesFilters, options?: RequestOptions): Promise<PagedData<Series>>`；
  - `getSeries(id: number, options?: RequestOptions): Promise<Series>`；
  - `listSeriesFiles(id: number, options?: RequestOptions): Promise<MediaFile[]>`；
  - `listCandidates(id: number, params?: CandidateParams, options?: RequestOptions): Promise<Candidate[]>`；
  - `matchSeries(id: number, body: MatchRequest): Promise<Series>`；
  - `clearSeriesMatch(id: number): Promise<Series>`；
  - `scrapeSeries(id: number, body?: ScrapeRequest): Promise<Task>`；
  - `matchLibrary(libraryId: number): Promise<Task>`；
  - `ignoreSeries(id: number): Promise<Series>`、`unignoreSeries(id: number): Promise<Series>`；
  - `queryKeys.seriesList(libraryId, filters)`、`queryKeys.series(id)`、`queryKeys.seriesFiles(id)`、`queryKeys.seriesCounts(libraryId)`、`queryKeys.candidates(id, params)`；
  - `seriesStateLabelKey`、`toneForSeriesState`、`confidenceTone`、`confidenceLabelKey`、`parseStateLabelKey`、`indexStateLabelKey`；
  - `formatConfidence(value: number | null | undefined): string`、`formatBytes(bytes: number): string`。

- [ ] **Step 1: 写失败的领域与 API 测试**

`frontend/tests/unit/domain-series.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import {
  candidateSchema,
  mediaFileSchema,
  seriesSchema,
  seriesStateSchema,
} from "@/domain/series";

const baseSeries = {
  id: 1,
  library_id: 3,
  folder_path: "/tv/Show",
  parsed_title: "Show",
  media_type: "tv",
  match_state: "unmatched",
};

describe("series schemas", () => {
  it("fills optional metadata defaults", () => {
    const series = seriesSchema.parse(baseSeries);
    expect(series).toMatchObject({
      parsed_year: null,
      provider: null,
      provider_subject_id: null,
      confidence: null,
      locked: false,
      title: null,
      original_title: null,
      genres: [],
      studios: [],
      external_ids: {},
      seasons: [],
    });
  });

  it("parses a detail with seasons and episodes", () => {
    const series = seriesSchema.parse({
      ...baseSeries,
      seasons: [
        {
          id: 9,
          season_number: 1,
          name: "Season 1",
          episodes: [{ id: 2, season_id: 9, episode_number: 1, title: "Pilot" }],
        },
      ],
    });
    expect(series.seasons[0]!.episodes[0]).toMatchObject({
      episode_number: 1,
      title: "Pilot",
      overview: null,
    });
  });

  it("accepts every match state and rejects unknown ones", () => {
    for (const state of seriesStateSchema.options) {
      expect(seriesSchema.parse({ ...baseSeries, match_state: state }).match_state).toBe(state);
    }
    expect(() => seriesSchema.parse({ ...baseSeries, match_state: "other" })).toThrow();
  });

  it("parses a media file with missing optional fields", () => {
    expect(
      mediaFileSchema.parse({
        id: 4,
        library_id: 3,
        endpoint_id: 1,
        path: "/tv/Show/Show.S01E01.mkv",
        parent_path: "/tv/Show",
        name: "Show.S01E01.mkv",
        ext: "mkv",
        size_bytes: 10,
        mtime_ms: 1,
        parse_state: "parsed",
        index_state: "active",
      }),
    ).toMatchObject({ season_number: null, episode_start: null, parse_confidence: null });
  });

  it("parses a candidate with all confidence fields", () => {
    expect(
      candidateSchema.parse({
        provider: "tmdb",
        subject_id: "100",
        media_type: "tv",
        title: "Show",
        confidence: 0.94,
      }),
    ).toMatchObject({ original_title: null, year: null, total_episodes: null, confidence: 0.94 });
  });
});
```

`frontend/tests/unit/api-series.spec.ts`：

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { setCsrfToken } from "@/api/client";
import {
  clearSeriesMatch,
  getSeries,
  listCandidates,
  listSeries,
  listSeriesFiles,
  matchLibrary,
  matchSeries,
  scrapeSeries,
} from "@/api/series";

const series = {
  id: 7,
  library_id: 3,
  folder_path: "/tv/Show",
  parsed_title: "Show",
  media_type: "tv",
  match_state: "unmatched",
};

const task = { id: 9, type: "scrape", status: "pending", progress: 0, created_at_ms: 1 };

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => setCsrfToken(""));

describe("series api", () => {
  it("sends list filters and aborts with the caller signal", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ code: 0, data: { items: [series], total: 1, page: 2, page_size: 50 } }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();

    const page = await listSeries(3, { state: "low_confidence", q: "show", page: 2, page_size: 50 }, { signal: controller.signal });

    expect(page.total).toBe(1);
    const request = fetchMock.mock.calls[0]![0] as Request;
    const url = new URL(request.url);
    expect(url.pathname).toBe("/api/v1/libraries/3/series");
    expect(url.searchParams.get("state")).toBe("low_confidence");
    expect(url.searchParams.get("q")).toBe("show");
    expect(url.searchParams.get("page")).toBe("2");
    expect(request.signal).toBe(controller.signal);
  });

  it("gets a detail, its files and its candidates", async () => {
    const fetchMock = vi.fn().mockImplementation((request: Request) => {
      const path = new URL(request.url).pathname;
      if (path.endsWith("/files")) return Promise.resolve(jsonResponse({ code: 0, data: [] }));
      if (path.endsWith("/candidates")) return Promise.resolve(jsonResponse({ code: 0, data: [] }));
      return Promise.resolve(jsonResponse({ code: 0, data: series }));
    });
    vi.stubGlobal("fetch", fetchMock);

    await getSeries(7);
    await listSeriesFiles(7);
    await listCandidates(7, { query: "show", provider: "tmdb" });

    const calls = fetchMock.mock.calls.map((call) => call[0] as Request);
    expect(calls.map((call) => new URL(call.url).pathname)).toEqual([
      "/api/v1/series/7",
      "/api/v1/series/7/files",
      "/api/v1/series/7/candidates",
    ]);
    expect(new URL(calls[2]!.url).searchParams.get("provider")).toBe("tmdb");
  });

  it("locks, clears, scrapes and auto-matches", async () => {
    const fetchMock = vi.fn().mockImplementation((request: Request) => {
      const path = new URL(request.url).pathname;
      if (path.endsWith("/scrape") || path.endsWith("/match") && path.startsWith("/api/v1/libraries")) {
        return Promise.resolve(jsonResponse({ code: 0, data: task }));
      }
      return Promise.resolve(jsonResponse({ code: 0, data: series }));
    });
    vi.stubGlobal("fetch", fetchMock);

    await matchSeries(7, { provider: "tmdb", subject_id: "100", lock: true });
    await clearSeriesMatch(7);
    await scrapeSeries(7, {});
    await matchLibrary(3);

    const calls = fetchMock.mock.calls.map((call) => call[0] as Request);
    expect(calls.map((call) => new URL(call.url).pathname)).toEqual([
      "/api/v1/series/7/match",
      "/api/v1/series/7/match",
      "/api/v1/series/7/scrape",
      "/api/v1/libraries/3/match",
    ]);
    expect(calls.map((call) => call.method)).toEqual(["PATCH", "DELETE", "POST", "POST"]);
    await expect(calls[0]!.clone().json()).resolves.toEqual({
      provider: "tmdb",
      subject_id: "100",
      lock: true,
    });
    await expect(calls[2]!.clone().json()).resolves.toEqual({});
  });
});
```

`frontend/tests/unit/api-query-keys.spec.ts` 新增：

```ts
it("scopes review keys under the series root", () => {
  expect(queryKeys.seriesList(3, { state: "unmatched", page: 1 })).toEqual([
    "series",
    3,
    { page: 1, state: "unmatched" },
  ]);
  expect(queryKeys.series(7)).toEqual(["series", 7]);
  expect(queryKeys.seriesFiles(7)).toEqual(["series", 7, "files"]);
  expect(queryKeys.seriesCounts(3)).toEqual(["series", "counts", 3]);
  expect(queryKeys.candidates(7, { query: "show", provider: "tmdb" })).toEqual([
    "candidates",
    7,
    { provider: "tmdb", query: "show" },
  ]);
});
```

`frontend/tests/unit/labels.spec.ts` 新增：

```ts
it("maps series states, confidence and file states", () => {
  expect(seriesStateLabelKey("low_confidence")).toBe("seriesState.low_confidence");
  expect(toneForSeriesState("unmatched")).toBe("danger");
  expect(toneForSeriesState("low_confidence")).toBe("warning");
  expect(toneForSeriesState("matched")).toBe("success");
  expect(toneForSeriesState("locked")).toBe("info");
  expect(toneForSeriesState("ignored")).toBe("muted");
  expect(confidenceTone(0.85)).toBe("success");
  expect(confidenceTone(0.6)).toBe("warning");
  expect(confidenceTone(0.59)).toBe("danger");
  expect(confidenceTone(null)).toBe("muted");
  expect(confidenceLabelKey(0.9)).toBe("confidence.high");
  expect(parseStateLabelKey("unrecognized")).toBe("parseState.unrecognized");
  expect(parseStateLabelKey("mystery")).toBe("parseState.unknown");
  expect(indexStateLabelKey("missing")).toBe("indexState.missing");
});
```

`frontend/tests/unit/format.spec.ts` 新增：

```ts
it("formats confidence and file sizes honestly", () => {
  expect(formatConfidence(0.8)).toBe("0.80");
  expect(formatConfidence(null)).toBe("—");
  expect(formatBytes(0)).toBe("0 B");
  expect(formatBytes(1024)).toBe("1.0 KB");
  expect(formatBytes(1536)).toBe("1.5 KB");
  expect(formatBytes(1024 * 1024)).toBe("1.0 MB");
});
```

`frontend/tests/unit/i18n-stage3.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";

const t = (key: string): string => (i18n.global.te(key) ? i18n.global.t(key) : key);

describe("stage 3 copy", () => {
  it("defines every stage 3 key", () => {
    for (const key of [
      "nav.review",
      "review.title",
      "review.entryTitle",
      "review.queue",
      "review.searchPlaceholder",
      "review.emptyFilterTitle",
      "review.selectSeries",
      "review.parsed",
      "review.matched",
      "review.scrape",
      "review.clearMatch",
      "review.clearMatchTitle",
      "review.ignore",
      "review.unignore",
      "review.candidates",
      "review.candidateSearch",
      "review.candidateEmpty",
      "review.candidateError",
      "review.candidateLock",
      "review.candidateLockAndScrape",
      "review.candidateManual",
      "review.candidateManualId",
      "review.batchSelected",
      "review.batchAction",
      "review.batchStop",
      "review.batchFailed",
      "review.batchSummary",
      "review.autoMatch",
      "review.autoMatchTitle",
      "review.mobileBack",
      "review.files",
      "review.files.columns.file",
      "review.files.columns.size",
      "review.files.columns.parseState",
      "seriesState.unmatched",
      "seriesState.low_confidence",
      "seriesState.matched",
      "seriesState.locked",
      "seriesState.ignored",
      "confidence.high",
      "parseState.parsed",
      "indexState.active",
      "dashboard.goReview",
      "library.review",
    ]) {
      expect(t(key), key).not.toBe(key);
    }
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/unit/domain-series.spec.ts tests/unit/api-series.spec.ts tests/unit/api-query-keys.spec.ts tests/unit/labels.spec.ts tests/unit/format.spec.ts tests/unit/i18n-stage3.spec.ts`

Expected: FAIL — `@/domain/series` 与 `@/api/series` 不存在，新增 key / helper 未定义。

- [ ] **Step 3: 实现领域 schema**

`frontend/src/domain/series.ts`：

- 用 `z.looseObject` 定义 `episodeSchema`、`seasonSchema`、`seriesSchema`、`mediaFileSchema`、`candidateSchema`，字段与生成类型 `SeriesOut` / `SeasonOut` / `EpisodeOut` / `MediaFileOut` / `CandidateOut` 一一对应。
- 所有可空字段 `.nullable().default(null)`；`genres` / `studios` / `seasons` / `episodes` 默认 `[]`；`external_ids` 默认 `{}`。
- `seriesStateSchema = z.enum(["unmatched", "low_confidence", "matched", "locked", "ignored"])`；`SERIES_STATES = seriesStateSchema.options`。
- 导出 `seriesPageSchema = pagedSchema(seriesSchema)`。
- `mediaFileSchema` 必须保留后端全部字段（`parse_state`、`index_state`、`quality`、`version` 等），不要裁剪。

- [ ] **Step 4: 实现 API 模块与 Query keys**

`frontend/src/api/series.ts`：

- 每个 GET 都把 `options.signal` 传到 `api.GET(..., { signal })`；查询参数逐项构造，不传 `undefined`（沿用 `api/tasks.ts` 的写法）。
- `listSeries` 对 `state` / `q` / `page` / `page_size` 逐一赋值；响应经 `parseResponse(seriesPageSchema, ...)`。
- `listCandidates` 对 `query` / `provider` 逐一赋值；响应 `z.array(candidateSchema)`。
- `matchSeries` / `clearSeriesMatch` / `ignoreSeries` / `unignoreSeries` 返回 `seriesSchema`；`scrapeSeries` / `matchLibrary` 返回 `taskDetailSchema`。
- `scrapeSeries` 的 `body` 默认 `{}`，调用 `api.POST("/api/v1/series/{series_id}/scrape", { params: { path: { series_id: id } }, body })`。

`frontend/src/api/query-keys.ts` 增加：

```ts
seriesList: (libraryId: number, filters: SeriesFilters = {}) =>
  ["series", libraryId, normalizeFilters(filters)] as const,
series: (id: number) => ["series", id] as const,
seriesFiles: (id: number) => ["series", id, "files"] as const,
seriesCounts: (libraryId: number) => ["series", "counts", libraryId] as const,
candidates: (id: number, params: CandidateParams = {}) =>
  ["candidates", id, normalizeFilters(params)] as const,
```

保留现有 `seriesRoot = ["series"]`；所有审核 key 都在其前缀下（候选 key 除外，锁定后显式失效）。

- [ ] **Step 5: 实现标签、格式化与文案**

- `labels.ts`：从 `@/domain/series` 引入 `SeriesState`；新增 `seriesStateLabelKey`、`toneForSeriesState`、`confidenceTone`、`confidenceLabelKey`、`parseStateLabelKey`、`indexStateLabelKey`。阈值固定 `0.85` / `0.60`；`null` 置信度返回 `confidence.unknown` 与 `muted`。
- `format.ts`：`formatConfidence` 用 `toFixed(2)`，非数字返回 `—`；`formatBytes` 用 1024 进制，`B` 取整，其余保留 1 位小数，负数 / 非有限值返回 `—`。
- `zh-CN.json` 增加本计划 Interfaces 与实际用到的全部 `review.*`、`seriesState.*`、`confidence.*`、`parseState.*`、`indexState.*`、`nav.review`、`dashboard.goReview`、`dashboard.review`、`library.review` key。文案按设计文档：直接、动词开头、空状态邀请动作；示例：
  - `review.emptyFilterTitle` = `这个筛选下没有剧集`
  - `review.candidateEmpty` = `没有找到候选。换个关键词，或直接输入 TMDB / Bangumi ID。`
  - `review.autoMatchBody` = `将重新匹配未锁定且未匹配 / 低置信度的剧集；已锁定的不会被覆盖。`
  - `review.batchSelected` = `已选 {count} / {max}`

- [ ] **Step 6: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/unit/domain-series.spec.ts tests/unit/api-series.spec.ts tests/unit/api-query-keys.spec.ts tests/unit/labels.spec.ts tests/unit/format.spec.ts tests/unit/i18n-stage3.spec.ts`

Expected: PASS。

- [ ] **Step 7: 提交**

```bash
git add frontend/src/domain/series.ts frontend/src/api/series.ts frontend/src/api/query-keys.ts frontend/src/lib/labels.ts frontend/src/lib/format.ts frontend/src/i18n/zh-CN.json frontend/tests/unit/domain-series.spec.ts frontend/tests/unit/api-series.spec.ts frontend/tests/unit/api-query-keys.spec.ts frontend/tests/unit/labels.spec.ts frontend/tests/unit/format.spec.ts frontend/tests/unit/i18n-stage3.spec.ts
git commit -m "feat(frontend): add series review schemas and api"
```

---

### Task 2：审核筛选、排序与键盘纯函数

**Files:**
- Create: `frontend/src/lib/review-filters.ts`
- Create: `frontend/src/lib/review.ts`
- Test: `frontend/tests/unit/review-filters.spec.ts`
- Test: `frontend/tests/unit/review-helpers.spec.ts`

**Interfaces:**
- Consumes: `SERIES_STATES`、`SeriesState`、`Series`、`Candidate`、`REVIEW_STATES`。
- Produces:
  - `REVIEW_STATES = ["unmatched", "low_confidence", "matched", "locked", "ignored"] as const`；
  - `DEFAULT_REVIEW_STATE: SeriesState = "unmatched"`；
  - `type ReviewFilters = { state: SeriesState; q?: string; series?: number; page: number; page_size: number }`；
  - `parseReviewFilters(query: Record<string, unknown>): ReviewFilters`；
  - `reviewFilterQuery(filters: ReviewFilters): Record<string, string | number>`；
  - `changeReviewFilters(filters: ReviewFilters, patch: Partial<ReviewFilters>): ReviewFilters`；
  - `sortSeriesForReview(series: Series[]): Series[]`；
  - `seriesDisplayTitle(series: Series): string`；
  - `episodeCode(seasonNumber: number, episodeNumber: number, episodeEnd?: number | null): string`；
  - `nextSeriesId(ids: number[], currentId: number | null, direction: 1 | -1): number | null`；
  - `isEditableTarget(target: EventTarget | null): boolean`。

- [ ] **Step 1: 写失败的纯函数测试**

`frontend/tests/unit/review-filters.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import {
  changeReviewFilters,
  parseReviewFilters,
  reviewFilterQuery,
} from "@/lib/review-filters";

describe("review filters", () => {
  it("defaults to unmatched, page 1 and page size 50", () => {
    expect(parseReviewFilters({})).toEqual({
      state: "unmatched",
      page: 1,
      page_size: 50,
    });
  });

  it("restores every valid URL value", () => {
    expect(
      parseReviewFilters({
        state: "low_confidence",
        q: " show ",
        series: "7",
        page: "2",
        page_size: "100",
      }),
    ).toEqual({
      state: "low_confidence",
      q: "show",
      series: 7,
      page: 2,
      page_size: 100,
    });
  });

  it("falls back on invalid values", () => {
    expect(
      parseReviewFilters({
        state: "unknown",
        series: "-1",
        page: "0",
        page_size: "999",
      }),
    ).toEqual({ state: "unmatched", page: 1, page_size: 50 });
  });

  it("serializes defaults and optional values", () => {
    expect(
      reviewFilterQuery({ state: "matched", q: "show", series: 7, page: 2, page_size: 100 }),
    ).toEqual({ state: "matched", q: "show", series: 7, page: 2, page_size: 100 });
    expect(reviewFilterQuery({ state: "locked", page: 1, page_size: 50 })).toEqual({
      state: "locked",
      page: 1,
      page_size: 50,
    });
  });

  it("resets page and selection when state or query changes", () => {
    const current = { state: "unmatched" as const, q: "show", series: 7, page: 3, page_size: 50 };
    expect(changeReviewFilters(current, { state: "locked" })).toEqual({
      state: "locked",
      q: "show",
      page: 1,
      page_size: 50,
    });
    expect(changeReviewFilters(current, { q: "" })).toEqual({
      state: "unmatched",
      page: 1,
      page_size: 50,
    });
    expect(changeReviewFilters(current, { page: 4 })).toEqual({
      ...current,
      page: 4,
    });
  });
});
```

`frontend/tests/unit/review-helpers.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import type { Series } from "@/domain/series";
import {
  episodeCode,
  isEditableTarget,
  nextSeriesId,
  seriesDisplayTitle,
  sortSeriesForReview,
} from "@/lib/review";

function series(input: Partial<Series> & { id: number; match_state: Series["match_state"]; parsed_title: string }): Series {
  return {
    library_id: 1,
    folder_path: "/tv/x",
    parsed_year: null,
    media_type: "tv",
    provider: null,
    provider_subject_id: null,
    confidence: null,
    locked: false,
    title: null,
    original_title: null,
    overview: null,
    premiered_date: null,
    status: null,
    rating: null,
    votes: null,
    genres: [],
    studios: [],
    external_ids: {},
    poster_url: null,
    fanart_url: null,
    total_seasons: null,
    total_episodes: null,
    last_scraped_at_ms: null,
    seasons: [],
    ...input,
  };
}

describe("review helpers", () => {
  it("sorts low confidence ascending and the rest by title", () => {
    const sorted = sortSeriesForReview([
      series({ id: 1, match_state: "low_confidence", parsed_title: "B", confidence: 0.81 }),
      series({ id: 2, match_state: "matched", parsed_title: "C", confidence: 0.9 }),
      series({ id: 3, match_state: "low_confidence", parsed_title: "A", confidence: 0.62 }),
      series({ id: 4, match_state: "matched", parsed_title: "A", confidence: 0.9 }),
    ]);
    expect(sorted.map((item) => item.id)).toEqual([3, 1, 4, 2]);
  });

  it("prefers the matched title and falls back to the parsed title", () => {
    expect(seriesDisplayTitle(series({ id: 1, match_state: "matched", parsed_title: "Show", title: "剧名" }))).toBe("剧名");
    expect(seriesDisplayTitle(series({ id: 1, match_state: "unmatched", parsed_title: "Show" }))).toBe("Show");
  });

  it("formats single and multi episode codes", () => {
    expect(episodeCode(1, 2)).toBe("S01E02");
    expect(episodeCode(1, 2, 4)).toBe("S01E02-E04");
  });

  it("moves selection without wrapping", () => {
    expect(nextSeriesId([1, 2, 3], 1, 1)).toBe(2);
    expect(nextSeriesId([1, 2, 3], 3, 1)).toBe(3);
    expect(nextSeriesId([1, 2, 3], null, 1)).toBe(1);
    expect(nextSeriesId([], null, 1)).toBeNull();
  });

  it("detects editable targets", () => {
    expect(isEditableTarget(document.createElement("input"))).toBe(true);
    expect(isEditableTarget(document.createElement("select"))).toBe(true);
    expect(isEditableTarget(document.createElement("textarea"))).toBe(true);
    expect(isEditableTarget(document.createElement("button"))).toBe(false);
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/unit/review-filters.spec.ts tests/unit/review-helpers.spec.ts`

Expected: FAIL — 模块不存在。

- [ ] **Step 3: 实现筛选与纯函数**

- `review-filters.ts`：`parseReviewFilters` 只接受数组 query 的第一个字符串；`state` 必须在 `REVIEW_STATES` 内；`page` 正整数、`page_size` 仅 `50|100|200`；`series` 正整数；`q` 去首尾空格后为空则省略。
- `changeReviewFilters`：`patch` 含 `state` 或 `q` 且不含 `series` 时删除 `series` 并把 `page` 置 1；`page` / `page_size` 变更保留选中；`state` 必须是合法值。
- `review.ts`：排序不修改入参；`low_confidence` 按 `confidence` 升序，`null` 排最后；其余按 `parsed_title.localeCompare(..., "zh-CN")`；`nextSeriesId` 在边界返回当前 id，无当前选中时返回首项；`isEditableTarget` 检查 `INPUT/SELECT/TEXTAREA` 与 `isContentEditable`。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/unit/review-filters.spec.ts tests/unit/review-helpers.spec.ts`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/lib/review-filters.ts frontend/src/lib/review.ts frontend/tests/unit/review-filters.spec.ts frontend/tests/unit/review-helpers.spec.ts
git commit -m "feat(frontend): add review filter and queue helpers"
```

---

### Task 3：批量串行队列 composable

**Files:**
- Create: `frontend/src/composables/useReviewBatch.ts`
- Test: `frontend/tests/unit/review-batch.spec.ts`

**Interfaces:**
- Consumes: `Series`、`Task`、`AppError`、`normalizeError`。
- Produces:
  - `MAX_BATCH_ITEMS = 20`；
  - `type ReviewBatchStatus = "queued" | "locking" | "scraping" | "done" | "failed" | "skipped"`；
  - `type ReviewBatchSkipReason = "noCurrentMatch" | null`；
  - `interface ReviewBatchItem { seriesId: number; title: string; status: ReviewBatchStatus; locked: boolean; error: AppError | null; skipReason: ReviewBatchSkipReason }`；
  - `useReviewBatch(deps: { match(series: Series): Promise<Series>; scrape(series: Series): Promise<Task> })` 返回 `{ items, running, stopped, start(series: Series[]): Promise<void>, stop(): void, reset(): void }`。

- [ ] **Step 1: 写失败的队列测试**

`frontend/tests/unit/review-batch.spec.ts`：

```ts
import { describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { useReviewBatch } from "@/composables/useReviewBatch";
import type { Series } from "@/domain/series";

function series(id: number, provider: string | null = "tmdb"): Series {
  return {
    id,
    library_id: 1,
    folder_path: `/tv/${id}`,
    parsed_title: `Show ${id}`,
    parsed_year: null,
    media_type: "tv",
    provider: provider as Series["provider"],
    provider_subject_id: provider ? String(id) : null,
    match_state: provider ? "matched" : "unmatched",
    confidence: provider ? 0.9 : null,
    locked: false,
    title: null,
    original_title: null,
    overview: null,
    premiered_date: null,
    status: null,
    rating: null,
    votes: null,
    genres: [],
    studios: [],
    external_ids: {},
    poster_url: null,
    fanart_url: null,
    total_seasons: null,
    total_episodes: null,
    last_scraped_at_ms: null,
    seasons: [],
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const task = { id: 1, type: "scrape", status: "pending", progress: 0, created_at_ms: 1 } as never;

describe("useReviewBatch", () => {
  it("runs items serially and locks before scraping", async () => {
    const order: string[] = [];
    const firstMatch = deferred<Series>();
    const batch = useReviewBatch({
      match: vi.fn(async (item) => {
        order.push(`match:${item.id}`);
        if (item.id === 1) return firstMatch.promise;
        return item;
      }),
      scrape: vi.fn(async (item) => {
        order.push(`scrape:${item.id}`);
        return task;
      }),
    });

    const run = batch.start([series(1), series(2)]);
    await Promise.resolve();
    expect(order).toEqual(["match:1"]);
    firstMatch.resolve(series(1));
    await run;

    expect(order).toEqual(["match:1", "scrape:1", "match:2", "scrape:2"]);
    expect(batch.items.value.map((item) => item.status)).toEqual(["done", "done"]);
  });

  it("marks unmatched items as skipped without calling the api", async () => {
    const match = vi.fn(async (item: Series) => item);
    const scrape = vi.fn(async () => task);
    const batch = useReviewBatch({ match, scrape });

    await batch.start([series(1, null), series(2)]);

    expect(batch.items.value[0]).toMatchObject({
      status: "skipped",
      skipReason: "noCurrentMatch",
    });
    expect(match).toHaveBeenCalledTimes(1);
    expect(batch.items.value[1]!.status).toBe("done");
  });

  it("keeps the lock when scraping fails", async () => {
    const batch = useReviewBatch({
      match: vi.fn(async (item: Series) => item),
      scrape: vi.fn(async () => {
        throw new AppError(42201, "TMDB 429", 422);
      }),
    });

    await batch.start([series(1)]);

    expect(batch.items.value[0]).toMatchObject({ status: "failed", locked: true });
    expect(batch.items.value[0]!.error?.message).toBe("TMDB 429");
  });

  it("stops queued items but lets the submitted item finish", async () => {
    const firstMatch = deferred<Series>();
    const scrape = vi.fn(async () => task);
    const batch = useReviewBatch({
      match: vi.fn(async (item: Series) => (item.id === 1 ? firstMatch.promise : item)),
      scrape,
    });

    const run = batch.start([series(1), series(2), series(3)]);
    await Promise.resolve();
    batch.stop();
    firstMatch.resolve(series(1));
    await run;

    expect(batch.items.value.map((item) => item.status)).toEqual(["skipped", "skipped", "skipped"]);
    expect(scrape).not.toHaveBeenCalled();
  });

  it("caps a batch at 20 items", async () => {
    const batch = useReviewBatch({
      match: vi.fn(async (item: Series) => item),
      scrape: vi.fn(async () => task),
    });
    await batch.start(Array.from({ length: 25 }, (_, index) => series(index + 1)));
    expect(batch.items.value).toHaveLength(20);
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/unit/review-batch.spec.ts`

Expected: FAIL — 模块不存在。

- [ ] **Step 3: 实现 composable**

- 用 `ref<ReviewBatchItem[]>([])`、`ref(false)` 保存状态；`start` 先切片 `MAX_BATCH_ITEMS`。
- 顺序：无 `provider` / `provider_subject_id` → `skipped + noCurrentMatch`；否则 `locking` → `await deps.match` → `locked = true`；若此时 `stopped` 已为 true，标记 `skipped` 并继续下一项（已提交的锁定不取消，但不再提交刮削）；否则 `scraping` → `await deps.scrape` → `done`。
- 任一请求抛错：`status = "failed"`、`error = normalizeError(error)`；继续后续项。`locked` 在锁定成功后保持 `true`。
- `stop()` 只置 `stopped = true` 并把仍为 `queued` 的项标为 `skipped`；不取消当前 promise。
- `reset()` 仅在 `running === false` 时清空列表并复位 `stopped`。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/unit/review-batch.spec.ts`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/composables/useReviewBatch.ts frontend/tests/unit/review-batch.spec.ts
git commit -m "feat(frontend): add serial review batch queue"
```

---

### Task 4：海报、置信度、状态、队列帧与季集 / 文件展示组件

**Files:**
- Create: `frontend/src/components/media/PosterFrame.vue`
- Create: `frontend/src/components/media/ConfidenceMeter.vue`
- Create: `frontend/src/components/media/MatchStatePill.vue`
- Create: `frontend/src/components/media/SeriesRow.vue`
- Create: `frontend/src/components/media/SeasonBlock.vue`
- Create: `frontend/src/components/media/FileTable.vue`
- Test: `frontend/tests/component/confidence-meter.spec.ts`
- Test: `frontend/tests/component/series-row.spec.ts`
- Test: `frontend/tests/component/season-block.spec.ts`
- Test: `frontend/tests/component/file-table.spec.ts`

**Interfaces:**
- `PosterFrame` props `{ src: string | null; alt: string; ratio?: "poster" | "wide"; fallback: string }`。
- `ConfidenceMeter` props `{ confidence: number | null; locked?: boolean }`；`aria-label` 含数值与文本；阈值取自 Task 1。
- `MatchStatePill` props `{ state: SeriesState }`。
- `SeriesRow` props `{ series: Series; index: number; selected: boolean }`；emit `select`；根元素 `data-testid="series-row-{id}"`。
- `SeasonBlock` props `{ season: Season; defaultOpen?: boolean }`。
- `FileTable` props `{ files: MediaFile[]; loading?: boolean }`。

- [ ] **Step 1: 写失败的组件测试**

`frontend/tests/component/confidence-meter.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import ConfidenceMeter from "@/components/media/ConfidenceMeter.vue";
import { i18n } from "@/i18n";

function mountMeter(confidence: number | null, locked = false) {
  return mount(ConfidenceMeter, {
    props: { confidence, locked },
    global: { plugins: [i18n] },
  });
}

describe("ConfidenceMeter", () => {
  it("uses success, warning and danger thresholds", () => {
    expect(mountMeter(0.9).get("[data-tone]").attributes("data-tone")).toBe("success");
    expect(mountMeter(0.7).get("[data-tone]").attributes("data-tone")).toBe("warning");
    expect(mountMeter(0.4).get("[data-tone]").attributes("data-tone")).toBe("danger");
    expect(mountMeter(null).get("[data-tone]").attributes("data-tone")).toBe("muted");
  });

  it("shows the numeric value, textual label and lock", () => {
    const wrapper = mountMeter(0.82, true);
    expect(wrapper.text()).toContain("0.82");
    expect(wrapper.text()).toContain("中");
    expect(wrapper.find("[data-testid='confidence-lock']").exists()).toBe(true);
  });
});
```

`frontend/tests/component/series-row.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SeriesRow from "@/components/media/SeriesRow.vue";
import type { Series } from "@/domain/series";
import { i18n } from "@/i18n";

const series: Series = {
  id: 7,
  library_id: 3,
  folder_path: "/tv/Show",
  parsed_title: "Show",
  parsed_year: 2020,
  media_type: "tv",
  provider: "tmdb",
  provider_subject_id: "100",
  match_state: "low_confidence",
  confidence: 0.62,
  locked: false,
  title: null,
  original_title: null,
  overview: null,
  premiered_date: null,
  status: null,
  rating: null,
  votes: null,
  genres: [],
  studios: [],
  external_ids: {},
  poster_url: null,
  fanart_url: null,
  total_seasons: null,
  total_episodes: null,
  last_scraped_at_ms: null,
  seasons: [],
};

describe("SeriesRow", () => {
  it("renders the index, title, confidence and state", () => {
    const wrapper = mount(SeriesRow, {
      props: { series, index: 2, selected: false },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("02");
    expect(wrapper.text()).toContain("Show");
    expect(wrapper.text()).toContain("0.62");
    expect(wrapper.text()).toContain("低置信度");
    expect(wrapper.get("button").attributes("tabindex")).toBe("-1");
  });

  it("marks the selected row and emits select", async () => {
    const wrapper = mount(SeriesRow, {
      props: { series, index: 2, selected: true },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get("button").attributes("tabindex")).toBe("0");
    expect(wrapper.get("button").attributes("aria-current")).toBe("true");
    await wrapper.get("button").trigger("click");
    expect(wrapper.emitted("select")).toEqual([[7]]);
  });

  it("falls back to a type block when the poster is missing", () => {
    const wrapper = mount(SeriesRow, {
      props: { series, index: 1, selected: false },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get("[data-testid='poster-fallback']").text()).toContain("电");
  });
});
```

`frontend/tests/component/season-block.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SeasonBlock from "@/components/media/SeasonBlock.vue";
import type { Season } from "@/domain/series";
import { i18n } from "@/i18n";

const season: Season = {
  id: 1,
  season_number: 1,
  name: "Season 1",
  overview: null,
  air_date: null,
  poster_url: null,
  episode_count: 2,
  episodes: [
    {
      id: 1,
      season_id: 1,
      episode_number: 1,
      title: "Pilot",
      overview: null,
      air_date: "2020-01-01",
      runtime_minutes: 45,
      still_url: null,
      rating: null,
    },
    {
      id: 2,
      season_id: 1,
      episode_number: 2,
      title: null,
      overview: null,
      air_date: null,
      runtime_minutes: null,
      still_url: null,
      rating: null,
    },
  ],
};

describe("SeasonBlock", () => {
  it("expands and collapses with aria-expanded", async () => {
    const wrapper = mount(SeasonBlock, {
      props: { season, defaultOpen: false },
      global: { plugins: [i18n] },
    });
    const button = wrapper.get("button");
    expect(button.attributes("aria-expanded")).toBe("false");
    await button.trigger("click");
    expect(button.attributes("aria-expanded")).toBe("true");
    expect(wrapper.text()).toContain("S01E01");
    expect(wrapper.text()).toContain("Pilot");
    expect(wrapper.text()).toContain("—");
  });
});
```

`frontend/tests/component/file-table.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import FileTable from "@/components/media/FileTable.vue";
import type { MediaFile } from "@/domain/series";
import { i18n } from "@/i18n";

const file: MediaFile = {
  id: 4,
  series_id: 7,
  library_id: 3,
  endpoint_id: 1,
  path: "/tv/Show/Show.S01E01.mkv",
  parent_path: "/tv/Show",
  name: "Show.S01E01.mkv",
  ext: "mkv",
  size_bytes: 1536,
  mtime_ms: 1,
  season_number: 1,
  episode_start: 1,
  episode_end: null,
  episode_title_hint: null,
  quality: null,
  source_tag: null,
  video_codec: null,
  audio_codec: null,
  release_group: null,
  subtitle_language: null,
  version: null,
  parse_state: "parsed",
  parse_confidence: 0.9,
  index_state: "active",
};

describe("FileTable", () => {
  it("renders real rows with size, episode and states", () => {
    const wrapper = mount(FileTable, {
      props: { files: [file] },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get("[data-testid='file-row-4']").text()).toContain("Show.S01E01.mkv");
    expect(wrapper.text()).toContain("S01E01");
    expect(wrapper.text()).toContain("1.5 KB");
    expect(wrapper.text()).toContain("已解析");
    expect(wrapper.text()).toContain("正常");
    expect(wrapper.text()).not.toContain("null");
  });

  it("shows an honest empty state and no fabricated rows", () => {
    const wrapper = mount(FileTable, {
      props: { files: [] },
      global: { plugins: [i18n] },
    });
    expect(wrapper.findAll("[data-testid^='file-row-']")).toHaveLength(0);
    expect(wrapper.text()).toContain("没有关联的媒体文件");
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/component/confidence-meter.spec.ts tests/component/series-row.spec.ts tests/component/season-block.spec.ts tests/component/file-table.spec.ts`

Expected: FAIL — 组件不存在。

- [ ] **Step 3: 实现组件**

- `PosterFrame`：有 `src` 时 `<img loading="lazy" decoding="async" :alt>`；加载失败或无 `src` 时渲染 `data-testid="poster-fallback"` 的色块 + `fallback` 文字；`ratio` 控制 2:3 / 16:9；1px 边框、无圆角。
- `ConfidenceMeter`：外层 `data-tone`；4px 条宽度为 `clamp(0, confidence, 1) * 100%`；文本 `formatConfidence` + `t(confidenceLabelKey)`；有值时根元素带 `role="meter"`、`aria-valuemin="0"`、`aria-valuemax="1"`、`aria-valuenow` 与 `aria-label`；`locked` 时显示 Lucide `Lock` 图标与 `review.locked` 文本，`data-testid="confidence-lock"`；无置信度显示「—」与 `confidence.unknown`。
- `MatchStatePill`：复用 `StatusBadge`，`toneForSeriesState` + `seriesStateLabelKey`。
- `SeriesRow`：`<li><button type="button" class="series-row" :tabindex="selected ? 0 : -1" :aria-current="selected ? 'true' : undefined">`；序号两位补零；海报、标题、年份、路径（`middleTruncate`，完整路径 `title`）、`ConfidenceMeter`、`MatchStatePill`。无海报时 `fallback` 取媒体类型标签首字（如「电」），完整标签放 `title`。选中态使用 1px `--accent` 内描边 + 左侧 2px 条。只 emit `select(series.id)`，不在组件内路由。
- `SeasonBlock`：`<button :aria-expanded>` + 季名 + 集数；展开后按集号排序，每行 `episodeCode`、标题（缺失「—」）、播出日期、时长；`data-testid="season-block-{seasonNumber}"`。
- `FileTable`：表格列「文件 / 路径 / 季 / 集 / 大小 / 解析状态 / 索引状态」；外层容器 `overflow-x: auto`（窄屏不撑破页面）；`loading` 显示骨架行；空数组显示 `review.noFiles`；所有缺失值「—」；`parseStateLabelKey` / `indexStateLabelKey`。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/component/confidence-meter.spec.ts tests/component/series-row.spec.ts tests/component/season-block.spec.ts tests/component/file-table.spec.ts`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/media/PosterFrame.vue frontend/src/components/media/ConfidenceMeter.vue frontend/src/components/media/MatchStatePill.vue frontend/src/components/media/SeriesRow.vue frontend/src/components/media/SeasonBlock.vue frontend/src/components/media/FileTable.vue frontend/tests/component/confidence-meter.spec.ts frontend/tests/component/series-row.spec.ts frontend/tests/component/season-block.spec.ts frontend/tests/component/file-table.spec.ts
git commit -m "feat(frontend): add review presentation components"
```

---

### Task 5：候选卡片与候选面板

**Files:**
- Create: `frontend/src/components/media/CandidateCard.vue`
- Create: `frontend/src/components/media/CandidatePanel.vue`
- Test: `frontend/tests/component/candidate-panel.spec.ts`

**Interfaces:**
- `CandidateCard` props `{ candidate: Candidate; active: boolean; locked: boolean; busy: boolean }`；emit `lock`、`lockAndScrape`。
- `CandidatePanel` props `{ series: Series; candidates: Candidate[]; loading: boolean; error: AppError | null; searched: boolean; searchedQuery: string; searchedProvider: Provider | null; busySubjectId?: string | null }`；emit `search({ query, provider }: { query: string; provider: Provider | null })`、`lock(candidate)`、`lockAndScrape(candidate)`、`manualLock({ provider, subjectId })`、`retry()`。
- 面板自己保存搜索草稿（关键词、来源、手动 ID 展开）；切换 `series.id` 时重置，默认关键词为 `series.parsed_title`，默认来源为「全部」。

- [ ] **Step 1: 写失败的候选面板测试**

`frontend/tests/component/candidate-panel.spec.ts`：

```ts
import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { AppError } from "@/api/normalize";
import CandidatePanel from "@/components/media/CandidatePanel.vue";
import type { Candidate, Series } from "@/domain/series";
import { i18n } from "@/i18n";

const series: Series = {
  id: 7,
  library_id: 3,
  folder_path: "/tv/Show",
  parsed_title: "Show",
  parsed_year: 2020,
  media_type: "tv",
  provider: "tmdb",
  provider_subject_id: "100",
  match_state: "matched",
  confidence: 0.9,
  locked: false,
  title: null,
  original_title: null,
  overview: null,
  premiered_date: null,
  status: null,
  rating: null,
  votes: null,
  genres: [],
  studios: [],
  external_ids: {},
  poster_url: null,
  fanart_url: null,
  total_seasons: null,
  total_episodes: null,
  last_scraped_at_ms: null,
  seasons: [],
};

const candidate: Candidate = {
  provider: "tmdb",
  subject_id: "100",
  media_type: "tv",
  title: "Show",
  original_title: null,
  year: 2020,
  poster_url: null,
  overview: null,
  total_episodes: 10,
  popularity: 12,
  vote_average: 8.1,
  confidence: 0.94,
};

function mountPanel(overrides: Record<string, unknown> = {}) {
  return mount(CandidatePanel, {
    props: {
      series,
      candidates: [],
      loading: false,
      error: null,
      searched: false,
      searchedQuery: "",
      searchedProvider: null,
      busySubjectId: null,
      ...overrides,
    },
    global: { plugins: [i18n] },
  });
}

describe("CandidatePanel", () => {
  it("does not search on mount and searches with the trimmed draft", async () => {
    const wrapper = mountPanel();
    expect(wrapper.text()).toContain("不会自动请求");
    await wrapper.get("[data-testid='candidate-query'] input").setValue("  Show  ");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    expect(wrapper.emitted("search")).toEqual([[{ query: "Show", provider: null }]]);
  });

  it("renders candidates and emits lock actions", async () => {
    const wrapper = mountPanel({ candidates: [candidate], searched: true, searchedQuery: "Show" });
    expect(wrapper.text()).toContain("0.94");
    await wrapper.get("[data-testid='candidate-lock-100']").trigger("click");
    expect(wrapper.emitted("lock")?.[0]?.[0]).toMatchObject({ subject_id: "100" });
  });

  it("keeps candidates when an error is present", () => {
    const wrapper = mountPanel({
      candidates: [candidate],
      searched: true,
      error: new AppError(42901, "请求过于频繁", 429),
    });
    expect(wrapper.findAll("[data-testid^='candidate-card-']")).toHaveLength(1);
    expect(wrapper.text()).toContain("42901");
    expect(wrapper.text()).toContain("已保留上次的候选");
  });

  it("validates the manual id and emits the lock request", async () => {
    const wrapper = mountPanel();
    await wrapper.get("[data-testid='candidate-manual-toggle']").trigger("click");
    await wrapper.get("[data-testid='candidate-manual-submit']").trigger("click");
    expect(wrapper.text()).toContain("请输入 TMDB / Bangumi ID");
    expect(wrapper.emitted("manualLock")).toBeUndefined();

    await wrapper.get("[data-testid='candidate-manual-id'] input").setValue(" 100 ");
    await wrapper.get("[data-testid='candidate-manual-submit']").trigger("click");
    expect(wrapper.emitted("manualLock")).toEqual([[{ provider: "tmdb", subjectId: "100" }]]);
    await flushPromises();
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/component/candidate-panel.spec.ts`

Expected: FAIL — 组件不存在。

- [ ] **Step 3: 实现候选卡片与面板**

- `CandidateCard`：海报、标题 + 原名、年份、媒体类型、总集数、评分 / 热度（缺失「—」）、`ConfidenceMeter`；`active` 时显示「当前匹配」；仅 `active && locked` 时按钮显示「已锁定」并禁用（当前匹配但未锁定仍可「锁定此匹配」）；`busy` 时按钮 loading；`data-testid="candidate-card-{subjectId}"`，按钮 `candidate-lock-{subjectId}` / `candidate-lock-scrape-{subjectId}`。
- `CandidatePanel`：
  - 顶部搜索表单：关键词（AppInput，`data-testid="candidate-query"`）、来源 select（全部 / TMDB / Bangumi）、搜索按钮（`data-testid="candidate-search"`）；「全部」emit `provider: null`。
  - 初始未搜索：显示 `review.candidateInitial`。
  - 加载：3 个骨架卡；空：`review.candidateEmpty`；错误：`code + message`，若已有候选追加 `review.candidateKeepPrevious`，并提供「重试」emit `retry`。
  - 候选列表按后端顺序渲染；`active = series.provider === candidate.provider && series.provider_subject_id === candidate.subject_id`。
  - 高级入口：按钮 `candidate-manual-toggle` 展开「来源 + ID」；空 ID 显示校验错误；提交 emit `manualLock`。
  - `watch(() => series.id, resetDraft)`；默认关键词 `series.parsed_title`，默认来源空（全部）。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/component/candidate-panel.spec.ts`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/media/CandidateCard.vue frontend/src/components/media/CandidatePanel.vue frontend/tests/component/candidate-panel.spec.ts
git commit -m "feat(frontend): add candidate card and panel"
```

---

### Task 6：剧集详情面板（解析 / 匹配 / 季集 / 文件 / 操作）

**Files:**
- Create: `frontend/src/components/media/SeriesDetailPanel.vue`
- Test: `frontend/tests/component/series-detail-panel.spec.ts`

**Interfaces:**
- `SeriesDetailPanel` props `{ series: Series; files: MediaFile[]; filesLoading: boolean; filesError: AppError | null }`。
- emit `scrape`、`clearMatch`、`ignore`、`unignore`、`openCandidates`。
- 内部标签 `seasons` / `files`，默认 `seasons`。

- [ ] **Step 1: 写失败的详情面板测试**

`frontend/tests/component/series-detail-panel.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SeriesDetailPanel from "@/components/media/SeriesDetailPanel.vue";
import type { Series } from "@/domain/series";
import { i18n } from "@/i18n";

const series: Series = {
  id: 7,
  library_id: 3,
  folder_path: "/tv/Show",
  parsed_title: "Show",
  parsed_year: 2020,
  media_type: "tv",
  provider: "tmdb",
  provider_subject_id: "100",
  match_state: "matched",
  confidence: 0.82,
  locked: false,
  title: "剧名",
  original_title: "Original",
  overview: "简介",
  premiered_date: "2020-01-01",
  status: "Ended",
  rating: 8.2,
  votes: 10,
  genres: ["剧情"],
  studios: ["Studio"],
  external_ids: {},
  poster_url: null,
  fanart_url: null,
  total_seasons: 1,
  total_episodes: 1,
  last_scraped_at_ms: null,
  seasons: [
    {
      id: 1,
      season_number: 1,
      name: "Season 1",
      overview: null,
      air_date: null,
      poster_url: null,
      episode_count: 1,
      episodes: [
        {
          id: 1,
          season_id: 1,
          episode_number: 1,
          title: "Pilot",
          overview: null,
          air_date: null,
          runtime_minutes: null,
          still_url: null,
          rating: null,
        },
      ],
    },
  ],
};

function mountPanel(overrides: Record<string, unknown> = {}) {
  return mount(SeriesDetailPanel, {
    props: {
      series,
      files: [],
      filesLoading: false,
      filesError: null,
      ...overrides,
    },
    global: { plugins: [i18n] },
  });
}

describe("SeriesDetailPanel", () => {
  it("shows parsed and matched rows and the locked state", () => {
    const wrapper = mountPanel({ series: { ...series, match_state: "locked", locked: true } });
    expect(wrapper.text()).toContain("解析");
    expect(wrapper.text()).toContain("匹配");
    expect(wrapper.text()).toContain("TMDB");
    expect(wrapper.text()).toContain("100");
    expect(wrapper.text()).toContain("0.82");
    expect(wrapper.text()).toContain("已锁定");
  });

  it("switches to files and shows real rows", () => {
    const wrapper = mountPanel({
      files: [
        {
          id: 4,
          series_id: 7,
          library_id: 3,
          endpoint_id: 1,
          path: "/tv/Show/Show.S01E01.mkv",
          parent_path: "/tv/Show",
          name: "Show.S01E01.mkv",
          ext: "mkv",
          size_bytes: 10,
          mtime_ms: 1,
          season_number: 1,
          episode_start: 1,
          episode_end: null,
          episode_title_hint: null,
          quality: null,
          source_tag: null,
          video_codec: null,
          audio_codec: null,
          release_group: null,
          subtitle_language: null,
          version: null,
          parse_state: "parsed",
          parse_confidence: null,
          index_state: "active",
        },
      ],
    });
    return wrapper.get("[data-testid='detail-tab-files']").trigger("click").then(() => {
      expect(wrapper.text()).toContain("Show.S01E01.mkv");
    });
  });

  it("emits scrape, clear, ignore and candidates", async () => {
    const wrapper = mountPanel();
    await wrapper.get("[data-testid='detail-scrape']").trigger("click");
    await wrapper.get("[data-testid='detail-candidates']").trigger("click");
    await wrapper.get("[data-testid='detail-clear']").trigger("click");
    await wrapper.get("[data-testid='detail-ignore']").trigger("click");
    expect(wrapper.emitted("scrape")).toHaveLength(1);
    expect(wrapper.emitted("openCandidates")).toHaveLength(1);
    expect(wrapper.emitted("clearMatch")).toHaveLength(1);
    expect(wrapper.emitted("ignore")).toHaveLength(1);
  });

  it("disables ignore for locked series and scrape without a match", () => {
    const locked = mountPanel({ series: { ...series, match_state: "locked", locked: true } });
    expect(locked.get("[data-testid='detail-ignore']").attributes("disabled")).toBeDefined();
    const unmatched = mountPanel({ series: { ...series, provider: null, provider_subject_id: null } });
    expect(unmatched.get("[data-testid='detail-scrape']").attributes("disabled")).toBeDefined();
  });

  it("shows the unignore action for an ignored series", async () => {
    const wrapper = mountPanel({ series: { ...series, match_state: "ignored" } });
    await wrapper.get("[data-testid='detail-unignore']").trigger("click");
    expect(wrapper.emitted("unignore")).toHaveLength(1);
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/component/series-detail-panel.spec.ts`

Expected: FAIL — 组件不存在。

- [ ] **Step 3: 实现详情面板**

- 头部：`PosterFrame`（2:3）、标题（`seriesDisplayTitle`）、原名 + 年份、`MatchStatePill`。
- 「解析」行：解析标题、年份；「匹配」行：来源、条目 ID、`ConfidenceMeter`、锁定状态；缺失显示「—」。
- 标签：`role="tablist"` 两个按钮「季 / 集」「文件」，`aria-selected`；文件标签内容 `FileTable`，`filesError` 显示 `ErrorState`，`filesLoading` 骨架。
- 操作区：`刮削`（`data-testid="detail-scrape"`，primary；无 provider 禁用并 `title` 说明）、`候选`（`detail-candidates`，打开候选抽屉 / 聚焦右栏）、`清除匹配`（`detail-clear`）、`忽略` / `取消忽略`（`detail-ignore` / `detail-unignore`）。已锁定禁用忽略并给出原因；已忽略显示取消忽略。
- 不提供生成计划 / 执行 / 撤销按钮。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/component/series-detail-panel.spec.ts`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/media/SeriesDetailPanel.vue frontend/tests/component/series-detail-panel.spec.ts
git commit -m "feat(frontend): add series detail and file panel"
```

---

### Task 7：审核入口、路由、导航计数与页面入口

**Files:**
- Create: `frontend/src/lib/review-entry.ts`
- Create: `frontend/src/pages/ReviewEntryPage.vue`
- Create: `frontend/src/pages/ReviewPage.vue`（占位，Task 8 替换为真实页面）
- Modify: `frontend/src/router/index.ts`
- Modify: `frontend/src/navigation.ts`
- Modify: `frontend/src/components/shell/SidebarNav.vue`
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`
- Modify: `frontend/src/i18n/zh-CN.json`
- Test: `frontend/tests/unit/review-entry.spec.ts`
- Test: `frontend/tests/component/review-entry-page.spec.ts`
- Test: `frontend/tests/unit/router-guards.spec.ts`
- Modify: `frontend/tests/component/app-shell.spec.ts`
- Modify: `frontend/tests/component/dashboard-page.spec.ts`
- Modify: `frontend/tests/component/library-detail-page.spec.ts`

**Interfaces:**
- `REVIEW_LAST_LIBRARY_KEY = "ms.review.lastLibrary"`；
- `readLastReviewLibrary(): number | null`、`rememberReviewLibrary(id: number): void`、`resolveReviewEntry(libraries: Library[], lastId: number | null): number | null`。
- `NavItem` 新增 `matchNames?: string[]`、`excludeNames?: string[]`；`badge?: "tasks" | "review"`。
- 路由：`/review` → `reviewEntry`；`/libraries/:id(\d+)/review` → `review`。

- [ ] **Step 1: 写失败的入口与导航测试**

`frontend/tests/unit/review-entry.spec.ts`：

```ts
import { afterEach, describe, expect, it } from "vitest";
import {
  readLastReviewLibrary,
  rememberReviewLibrary,
  resolveReviewEntry,
} from "@/lib/review-entry";
import type { Library } from "@/domain/library";

const library = { id: 3 } as Library;

afterEach(() => localStorage.clear());

describe("review entry", () => {
  it("remembers and reads the last reviewed library", () => {
    expect(readLastReviewLibrary()).toBeNull();
    rememberReviewLibrary(3);
    expect(readLastReviewLibrary()).toBe(3);
  });

  it("resolves only when the remembered library still exists", () => {
    expect(resolveReviewEntry([library], 3)).toBe(3);
    expect(resolveReviewEntry([library], 4)).toBeNull();
    expect(resolveReviewEntry([library], null)).toBeNull();
  });
});
```

`frontend/tests/component/review-entry-page.spec.ts`：

```ts
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { i18n } from "@/i18n";
import type { Library } from "@/domain/library";
import ReviewEntryPage from "@/pages/ReviewEntryPage.vue";
import { rememberReviewLibrary } from "@/lib/review-entry";

vi.mock("@/api/libraries", () => ({ listLibraries: vi.fn() }));
const librariesApi = await import("@/api/libraries");

const library = {
  id: 3,
  name: "剧集库",
  endpoint_id: 1,
  root_path: "/tv",
  media_type: "tv",
  default_provider: "tmdb",
  provider_fallback: [],
  language: "zh-CN",
  exclusions: {},
  templates: {},
  scan_schedule: null,
  auto_execute: false,
  writable: true,
  effective_writable: true,
  read_only_reason: null,
  stats: { series: 2, episodes: 2, unrecognized: 0, review_pending: 5, missing_files: 0 },
  last_scan_at_ms: null,
  created_at_ms: 1,
  updated_at_ms: 1,
} satisfies Library;

async function mountEntry() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/review", name: "reviewEntry", component: ReviewEntryPage },
      { path: "/libraries/:id/review", name: "review", component: { template: "<div />" } },
      { path: "/libraries/new", name: "libraryNew", component: { template: "<div />" } },
    ],
  });
  await router.push("/review");
  await router.isReady();
  const pinia = createPinia();
  setActivePinia(pinia);
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const plugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(ReviewEntryPage, {
    global: { plugins: [i18n, pinia, router, plugin] },
  });
  await flushPromises();
  return { wrapper, router };
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  vi.mocked(librariesApi.listLibraries).mockResolvedValue([library]);
});

describe("ReviewEntryPage", () => {
  it("lists libraries with their pending count", async () => {
    const { wrapper, router } = await mountEntry();
    expect(wrapper.text()).toContain("剧集库");
    expect(wrapper.text()).toContain("5");
    await wrapper.get("[data-testid='review-library-3']").trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("review");
  });

  it("redirects to the remembered library", async () => {
    rememberReviewLibrary(3);
    const { router } = await mountEntry();
    expect(router.currentRoute.value.name).toBe("review");
    expect(router.currentRoute.value.params.id).toBe("3");
  });
});
```

`router-guards.spec.ts` 新增：

```ts
it("registers the review routes", async () => {
  const router = makeRouter();
  expect(router.resolve("/review").name).toBe("reviewEntry");
  expect(router.resolve("/libraries/3/review").name).toBe("review");
  expect(router.resolve("/libraries/3/review").meta.titleKey).toBe("review.title");

  installGuards(router, fakeSession("login"));
  await router.push("/libraries/3/review");
  expect(router.currentRoute.value.name).toBe("login");
  expect(router.currentRoute.value.query.returnTo).toBe("/libraries/3/review");
});
```

`app-shell.spec.ts` 新增：mock `@/api/libraries` 返回含 `review_pending` 的库；断言审核导航项存在、badge 显示总数、`/libraries/3/review` 时审核项 `aria-current` 且媒体库项不激活。

`dashboard-page.spec.ts` 新增：待审核行按钮文案为「去审核」，点击后路由到 `review` 且 params.id 正确；书架行有「审核」按钮。

`library-detail-page.spec.ts` 新增：页头有 `data-testid="library-review"`，点击跳到审核路由。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/unit/review-entry.spec.ts tests/component/review-entry-page.spec.ts tests/unit/router-guards.spec.ts tests/component/app-shell.spec.ts tests/component/dashboard-page.spec.ts tests/component/library-detail-page.spec.ts`

Expected: FAIL — 路由 / 导航项 / 入口不存在。

- [ ] **Step 3: 实现入口、路由与导航**

- `review-entry.ts`：localStorage 读写包 `try/catch`；只接受正整数；`resolveReviewEntry` 返回匹配的库 id 或 `null`。
- `ReviewEntryPage.vue`：`useQuery(queryKeys.libraries, listLibraries)`；加载骨架 / `ErrorState`；库为空时 `EmptyState`（去创建媒体库）；有上次库时 `router.replace({ name: "review", params: { id } })` 并显示 `review.entryRedirecting`；否则列出媒体库（名称、`review_pending`、按钮 `data-testid="review-library-{id}"`，点击进入审核）。
- `router/index.ts`：在 `libraries/:id` 之后、`/:pathMatch` 之前添加两条路由；`ReviewPage.vue` 允许先创建空文件占位（Task 8 实现），保证本任务路由测试通过（占位组件 `defineComponent({ template: "<div />" })` 也可，但 Task 8 会替换为真实页面）。
- `navigation.ts`：工作分组加 `{ name: "review", labelKey: "nav.review", icon: ClipboardCheck, path: "/review", matchNames: ["review", "reviewEntry"], badge: "review" }`；媒体库项加 `excludeNames: ["review"]`。
- `SidebarNav.vue`：查询 `listLibraries`（`staleTime: 60_000`）计算 `review_pending` 总和；渲染 `item.badge === "review"` 的徽标（tone `warning`，`aria-label` 用 `review.badge`；补充 `[data-tone="warning"]` 徽标样式）；`isActive` 先看 `matchNames`，再看 `excludeNames`，最后按路径。
- `DashboardPage.vue`：待审核行按钮改为 `reviewQueue` 跳转 `{ name: "review", params: { id } }`，文案 `dashboard.goReview`；书架操作加「审核」按钮（`dashboard.review`），同样跳转。
- `LibraryDetailPage.vue`：页头操作加「审核」按钮（`data-testid="library-review"`），`router.push({ name: "review", params: { id: libraryId } })`。
- `zh-CN.json` 补 `review.entry*`、`review.badge`、`dashboard.goReview`、`dashboard.review`、`library.review`。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/unit/review-entry.spec.ts tests/component/review-entry-page.spec.ts tests/unit/router-guards.spec.ts tests/component/app-shell.spec.ts tests/component/dashboard-page.spec.ts tests/component/library-detail-page.spec.ts`

Expected: PASS。若 `ReviewPage.vue` 占位导致路由懒加载警告，可在 Task 8 替换；不得留下永远空白的生产入口。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/lib/review-entry.ts frontend/src/pages/ReviewEntryPage.vue frontend/src/pages/ReviewPage.vue frontend/src/router/index.ts frontend/src/navigation.ts frontend/src/components/shell/SidebarNav.vue frontend/src/pages/DashboardPage.vue frontend/src/pages/LibraryDetailPage.vue frontend/src/i18n/zh-CN.json frontend/tests/unit/review-entry.spec.ts frontend/tests/component/review-entry-page.spec.ts frontend/tests/unit/router-guards.spec.ts frontend/tests/component/app-shell.spec.ts frontend/tests/component/dashboard-page.spec.ts frontend/tests/component/library-detail-page.spec.ts
git commit -m "feat(frontend): add review entry points and navigation"
```

---

### Task 8：审核页骨架——队列、计数、URL、详情与移动端切换

**Files:**
- Create: `frontend/src/composables/useMediaQuery.ts`
- Create: `frontend/src/components/media/ReviewStateFilter.vue`
- Create: `frontend/src/components/media/ReviewQueue.vue`
- Modify: `frontend/src/pages/ReviewPage.vue`（替换 Task 7 占位）
- Modify: `frontend/src/components/base/Drawer.vue`
- Modify: `frontend/src/components/base/ConfirmDialog.vue`（新增 `confirmTestId`）
- Modify: `frontend/src/components/base/AppInput.vue`
- Modify: `frontend/tests/setup.ts`
- Test: `frontend/tests/component/review-queue.spec.ts`
- Test: `frontend/tests/component/review-page.spec.ts`
- Modify: `frontend/tests/component/drawer.spec.ts`
- Modify: `frontend/tests/component/confirm-dialog.spec.ts`
- Test: `frontend/tests/component/app-input.spec.ts`

**Interfaces:**
- `useMediaQuery(query: string): Ref<boolean>`：挂载时 `matchMedia`，监听 `change`，卸载时移除；无 `matchMedia` 时返回 `false`。
- `Drawer` 新增 `placement?: "right" | "bottom" | "auto"`，默认 `"right"`；`auto` 在 `max-width: 959px` 变为底部面板。
- `AppInput` 暴露 `focus(): void`。
- `ConfirmDialog` 新增可选 `confirmTestId?: string`，绑定到确认按钮的 `data-testid`；默认行为不变。
- `ReviewStateFilter` props `{ modelValue: SeriesState; counts: Record<SeriesState, number | null> }`；emit `update:modelValue`。
- `ReviewQueue` props `{ series: Series[]; counts: Record<SeriesState, number | null>; filters: ReviewFilters; total: number; loading: boolean; error: AppError | null; selectedId: number | null }`；emit `select(id)`、`change(state/q/page)`；暴露 `focusSearch()`。
- `ReviewPage` 查询：`getLibrary`、计数 `serialSeriesCounts`、列表 `listSeries`、详情 `getSeries`、文件 `listSeriesFiles`；URL 同步；移动端 `mobileDetail`。

- [ ] **Step 1: 写失败的队列与页面测试**

`frontend/tests/component/review-queue.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import ReviewQueue from "@/components/media/ReviewQueue.vue";
import type { Series } from "@/domain/series";
import { i18n } from "@/i18n";

vi.useFakeTimers();

const series = [
  { id: 1, parsed_title: "B", match_state: "unmatched" },
  { id: 2, parsed_title: "A", match_state: "low_confidence", confidence: 0.62 },
] as Series[];

function mountQueue() {
  return mount(ReviewQueue, {
    props: {
      series,
      counts: { unmatched: 12, low_confidence: 6, matched: 3, locked: 2, ignored: 1 },
      filters: { state: "unmatched", page: 1, page_size: 50 },
      total: 120,
      loading: false,
      error: null,
      selectedId: 1,
    },
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
}

describe("ReviewQueue", () => {
  it("renders state counts and the current page rows", () => {
    const wrapper = mountQueue();
    expect(wrapper.text()).toContain("未匹配");
    expect(wrapper.text()).toContain("12");
    expect(wrapper.findAll("[data-testid^='series-row-']")).toHaveLength(2);
    expect(wrapper.text()).toContain("按当前页排序");
  });

  it("debounces search and emits the trimmed value", async () => {
    const wrapper = mountQueue();
    await wrapper.get("[data-testid='review-search'] input").setValue(" show ");
    vi.advanceTimersByTime(300);
    expect(wrapper.emitted("change")?.[0]).toEqual([{ q: "show" }]);
  });

  it("emits select and page changes", async () => {
    const wrapper = mountQueue();
    await wrapper.get("[data-testid='series-row-2']").trigger("click");
    expect(wrapper.emitted("select")).toEqual([[2]]);
    await wrapper.get("[data-testid='review-next']").trigger("click");
    expect(wrapper.emitted("change")).toContainEqual([{ page: 2 }]);
  });
});
```

`frontend/tests/component/review-page.spec.ts`（新增，覆盖骨架；候选 / 键盘在 Task 9 扩展）：

```ts
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import type { Library } from "@/domain/library";
import type { Candidate, Series } from "@/domain/series";
import type { Task } from "@/domain/task";
import { i18n } from "@/i18n";
import ReviewPage from "@/pages/ReviewPage.vue";
import { installMatchMedia } from "../setup";

vi.mock("@/api/libraries", () => ({ getLibrary: vi.fn(), listLibraries: vi.fn() }));
vi.mock("@/api/series", () => ({
  listSeries: vi.fn(),
  getSeries: vi.fn(),
  listSeriesFiles: vi.fn(),
  listCandidates: vi.fn(),
  matchSeries: vi.fn(),
  clearSeriesMatch: vi.fn(),
  scrapeSeries: vi.fn(),
  matchLibrary: vi.fn(),
  ignoreSeries: vi.fn(),
  unignoreSeries: vi.fn(),
}));

const librariesApi = await import("@/api/libraries");
const seriesApi = await import("@/api/series");

const library = {
  id: 3,
  name: "剧集库",
  endpoint_id: 1,
  root_path: "/tv",
  media_type: "tv",
  default_provider: "tmdb",
  provider_fallback: [],
  language: "zh-CN",
  exclusions: {},
  templates: {},
  scan_schedule: null,
  auto_execute: false,
  writable: true,
  effective_writable: true,
  read_only_reason: null,
  stats: { series: 2, episodes: 2, unrecognized: 0, review_pending: 2, missing_files: 0 },
  last_scan_at_ms: null,
  created_at_ms: 1,
  updated_at_ms: 1,
} satisfies Library;

const low = {
  id: 2,
  library_id: 3,
  folder_path: "/tv/A",
  parsed_title: "A",
  parsed_year: null,
  media_type: "tv",
  provider: "tmdb",
  provider_subject_id: "100",
  match_state: "low_confidence",
  confidence: 0.62,
  locked: false,
  title: null,
  original_title: null,
  overview: null,
  premiered_date: null,
  status: null,
  rating: null,
  votes: null,
  genres: [],
  studios: [],
  external_ids: {},
  poster_url: null,
  fanart_url: null,
  total_seasons: null,
  total_episodes: null,
  last_scraped_at_ms: null,
  seasons: [],
} satisfies Series;

const high = { ...low, id: 1, parsed_title: "B", confidence: 0.91, match_state: "matched" } satisfies Series;

async function mountPage(
  path = "/libraries/3/review?state=unmatched&page=1&page_size=50",
  options: { wide?: boolean } = {},
) {
  installMatchMedia(true, (query) => options.wide !== false && query.includes("min-width: 1280px"));
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/libraries/3/review", name: "review", component: ReviewPage },
      { path: "/libraries/3", name: "libraryDetail", component: { template: "<div />" } },
    ],
  });
  await router.push(path);
  await router.isReady();
  const pinia = createPinia();
  setActivePinia(pinia);
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(ReviewPage, {
    global: { plugins: [i18n, pinia, router, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, router, queryClient };
}

beforeEach(() => {
  vi.clearAllMocks();
  document.body.innerHTML = "";
  vi.mocked(librariesApi.getLibrary).mockResolvedValue(library);
  vi.mocked(seriesApi.listSeries).mockImplementation(async (_id, filters) => {
    if (filters?.page_size === 1) {
      return { items: [], total: filters.state === "low_confidence" ? 6 : 12, page: 1, page_size: 1 };
    }
    return { items: [low, high], total: 2, page: 1, page_size: 50 };
  });
  vi.mocked(seriesApi.getSeries).mockResolvedValue(low);
  vi.mocked(seriesApi.listSeriesFiles).mockResolvedValue([]);
});

describe("ReviewPage shell", () => {
  it("restores filters from the URL and renders the queue and detail", async () => {
    const { wrapper } = await mountPage(
      "/libraries/3/review?state=unmatched&page=1&page_size=50&series=2",
    );
    expect(wrapper.text()).toContain("剧集库");
    expect(wrapper.findAll("[data-testid^='series-row-']")).toHaveLength(2);
    expect(wrapper.text()).toContain("解析");
    expect(wrapper.get("[data-testid='review-state-low_confidence']").text()).toContain("6");
  });

  it("selects a series without losing the filter", async () => {
    const { wrapper, router } = await mountPage();
    await wrapper.get("[data-testid='series-row-2']").trigger("click");
    expect(router.currentRoute.value.query).toMatchObject({
      state: "unmatched",
      page: "1",
      page_size: "50",
      series: "2",
    });
  });

  it("resets page and selection when the state changes", async () => {
    const { wrapper, router } = await mountPage("/libraries/3/review?state=unmatched&page=2&series=2");
    await wrapper.get("[data-testid='review-state-locked']").trigger("click");
    expect(router.currentRoute.value.query).toMatchObject({ state: "locked", page: "1" });
    expect(router.currentRoute.value.query.series).toBeUndefined();
  });

  it("switches back to the queue on mobile", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    expect(wrapper.get("[data-testid='review-root']").classes()).toContain("review--detail-open");
    await wrapper.get("[data-testid='review-mobile-back']").trigger("click");
    expect(wrapper.get("[data-testid='review-root']").classes()).not.toContain(
      "review--detail-open",
    );
  });

  it("shows the read-only reason but keeps review actions enabled", async () => {
    vi.mocked(librariesApi.getLibrary).mockResolvedValue({
      ...library,
      writable: false,
      effective_writable: false,
      read_only_reason: "驱动只读",
    });
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    expect(wrapper.text()).toContain("只读");
    expect(wrapper.text()).toContain("驱动只读");
    expect(wrapper.get("[data-testid='detail-scrape']").attributes("disabled")).toBeUndefined();
  });
});
```

`frontend/tests/component/app-input.spec.ts`（新增）与基础组件测试补充：

```ts
// app-input.spec.ts
import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { describe, expect, it } from "vitest";
import AppInput from "@/components/base/AppInput.vue";
import { i18n } from "@/i18n";

describe("AppInput focus", () => {
  it("exposes focus and focuses the native input", async () => {
    const wrapper = mount(AppInput, {
      props: { modelValue: "" },
      global: { plugins: [i18n] },
      attachTo: document.body,
    });
    (wrapper.vm as unknown as { focus: () => void }).focus();
    await nextTick();
    expect(document.activeElement).toBe(wrapper.get("input").element);
    wrapper.unmount();
  });
});
```

在 `tests/component/drawer.spec.ts` 追加：

```ts
it("applies the requested placement class", async () => {
  const wrapper = mount(Drawer, {
    props: { open: true, title: "候选", description: "候选列表", placement: "bottom" },
    slots: { default: "<p>内容</p>" },
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
  await nextTick();
  expect(document.querySelector('[role="dialog"]')?.className).toContain("drawer--bottom");
  wrapper.unmount();
});
```

在 `tests/component/confirm-dialog.spec.ts` 追加：

```ts
it("forwards confirmTestId to the confirm button", async () => {
  const wrapper = await mountDialog({ confirmTestId: "confirm-clear" });
  expect(document.querySelector("[data-testid='confirm-clear']")).not.toBeNull();
  wrapper.unmount();
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/component/review-queue.spec.ts tests/component/review-page.spec.ts tests/component/app-input.spec.ts tests/component/drawer.spec.ts tests/component/confirm-dialog.spec.ts`

Expected: FAIL — 组件 / 页面不存在或新 prop 未实现。

- [ ] **Step 3: 实现媒体查询、Drawer、AppInput 与队列**

- `useMediaQuery`：使用 `window.matchMedia`；挂载 / 卸载监听；测试环境用 `tests/setup.ts` 的可配置 stub。
- `tests/setup.ts`：把 `installMatchMedia(prefersDark = true, extra?: (query: string) => boolean)` 扩展为可选 matcher；默认行为不变。新测试传入 `(query) => query.includes("min-width: 1280px")` 模拟桌面。
- `Drawer`：新增 `placement` prop；根内容类 `drawer--${placement}`；`bottom` 样式为 `top:auto; left:0; right:0; bottom:0; width:100%; max-height:80vh; border-left:0; border-top:1px solid var(--line-strong)`；`auto` 默认右侧，`@media (max-width: 959px)` 改为底部。
- `AppInput`：给 `<input>` 加 `ref`，`defineExpose({ focus: () => inputRef.value?.focus() })`。
- `ConfirmDialog`：新增可选 prop `confirmTestId`，在确认按钮上绑定 `:data-testid="confirmTestId"`；现有调用不传时行为不变。
- `ReviewStateFilter`：五个按钮的 2 列网格，容器 `role="group"` 且有 `aria-label`，按钮 `aria-pressed`，`data-testid="review-state-{state}"`；标签包含 `t(seriesStateLabelKey(state))` 与计数（`null` 时「—」）。
- `ReviewQueue`：
  - 顶部筛选 + 搜索（`AppInput`，`data-testid="review-search"`，300ms 防抖，清空按钮）；
  - 列表使用 `sortSeriesForReview(series)`；每行 `SeriesRow`；行点击 emit `select`；首次进入页面时给帧加 320ms 显影（透明度 0.6 → 1、上移 8px → 0、帧间 24ms 错峰），只在首次加载触发，筛选 / 翻页不重放；`prefers-reduced-motion` 下移除位移与错峰；
  - 空状态：无库统计时「先扫描媒体库」+ 去扫描链接；否则「这个筛选下没有剧集」+ 清除搜索；
  - 分页：`data-testid="review-prev" / "review-next"`，显示 `第 {page} / {pages} 页`、`共 {total} 条`；页脚 `review.queueSortNote`；
  - `defineExpose({ focusSearch })`。

- [ ] **Step 4: 实现 ReviewPage 骨架**

- 读取 `route.params.id` 与 `parseReviewFilters(route.query)`；进入时 `rememberReviewLibrary(id)`。
- 查询：
  - `getLibrary(id)`；
  - 计数：单个 query，`queryKey: queryKeys.seriesCounts(id)`，`queryFn` 内 `Promise.all(REVIEW_STATES.map(state => listSeries(id,{state,page:1,page_size:1},{signal})))`，返回 `Record<SeriesState, number>`；`staleTime: 30_000`；
  - 列表：`queryKey: seriesList(id, { state, q, page, page_size })`，`queryFn: ({ signal }) => listSeries(...)`，`placeholderData: keepPreviousData`，`staleTime: 30_000`；
  - 详情：`enabled: selectedId !== null`，`queryKey: series(id)`，`staleTime: 30_000`；
  - 文件：`enabled: selectedId !== null`，`queryKey: seriesFiles(id)`，`staleTime: 30_000`。
- `updateFilters(patch)` 使用 `changeReviewFilters` → `router.push({ query: reviewFilterQuery(next) })`；`selectSeries(id)` 只覆盖 `series`，保留其余 query；`mobileDetail` 初始为 `Boolean(filters.series)`，选择时置 true，`watch` 到 `filters.series == null` 时置 false。
- 布局：`review__grid` 三栏（320 / 1fr / 380）；`@media (max-width: 1279px)` 两栏并隐藏内联候选；`@media (max-width: 959px)` 单栏，`review--detail-open` 时隐藏队列、显示详情，`.review__mobile-back` 仅窄屏显示。根元素 `data-testid="review-root"`；队列容器 `data-testid="review-queue"`；详情容器 `data-testid="review-detail"`。
- 页头：返回媒体库链接、库名 + 「审核」、`ReadOnlyBadge`；当 `effective_writable === false` 时额外显示一行 `read_only_reason`（允许审核 / 锁定 / 刮削的说明）；`data-testid="review-refresh"` 只失效 `seriesRoot`。
- 详情：`SeriesDetailPanel`；无选中时 `EmptyState`（`review.selectSeries`）；详情加载骨架；错误 `ErrorState`。
- 基本动作（本任务先实现，Task 9 扩展候选与键盘）：刮削、清除匹配（`ConfirmDialog`）、忽略 / 取消忽略；成功后失效 `seriesRoot`，刮削同时失效 `tasksRoot`；toast。
- 不渲染「生成计划」；候选内联列占位为 `review.candidates` 标题，Task 9 接入。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/component/review-queue.spec.ts tests/component/review-page.spec.ts tests/component/app-input.spec.ts tests/component/drawer.spec.ts tests/component/confirm-dialog.spec.ts`

Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/composables/useMediaQuery.ts frontend/src/components/media/ReviewStateFilter.vue frontend/src/components/media/ReviewQueue.vue frontend/src/pages/ReviewPage.vue frontend/src/components/base/Drawer.vue frontend/src/components/base/ConfirmDialog.vue frontend/src/components/base/AppInput.vue frontend/tests/setup.ts frontend/tests/component/app-input.spec.ts frontend/tests/component/drawer.spec.ts frontend/tests/component/confirm-dialog.spec.ts frontend/tests/component/review-queue.spec.ts frontend/tests/component/review-page.spec.ts
git commit -m "feat(frontend): add review workbench shell"
```

---

### Task 9：候选搜索、锁定 / 清除 / 刮削与键盘操作

**Files:**
- Modify: `frontend/src/pages/ReviewPage.vue`
- Modify: `frontend/tests/component/review-page.spec.ts`（追加候选 / 动作 / 键盘 describe）

**Interfaces:**
- 页面新增候选查询状态：`candidateQuery`、`candidateProvider`、`candidateSearched`；查询 key `queryKeys.candidates(id, { query, provider })`。
- `lockCandidate(candidate)`、`lockAndScrape(candidate)`、`manualLock({ provider, subjectId })`、`clearMatch()`、`scrapeSelected()`、`ignoreSelected()`。
- 键盘：`J/K` 上下选择、`Enter` 打开详情、`L` 锁定首选候选、`S` 刮削、`/` 聚焦搜索、`Esc` 关闭候选抽屉 / 返回队列。

- [ ] **Step 1: 写失败的候选与动作测试**

在 `review-page.spec.ts` 顶部的 fixture 区追加：

```ts
const candidate: Candidate = {
  provider: "tmdb",
  subject_id: "100",
  media_type: "tv",
  title: "Show",
  original_title: null,
  year: 2020,
  poster_url: null,
  overview: null,
  total_episodes: 10,
  popularity: 12,
  vote_average: 8.1,
  confidence: 0.94,
};

const task: Task = {
  id: 9,
  type: "scrape",
  status: "pending",
  progress: 0,
  counts: {},
  library_id: 3,
  plan_id: null,
  retry_of_task_id: null,
  params: {},
  result: null,
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at_ms: 1,
  started_at_ms: null,
  finished_at_ms: null,
};
```

并在同一文件追加（复用上面的 `mountPage`、`seriesApi`、`queryKeys`、`AppError` 与 `flushPromises`）：

```ts
function pressKey(key: string): void {
  window.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
}

describe("ReviewPage candidates and keyboard", () => {
  it("does not request candidates until the user searches", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    expect(seriesApi.listCandidates).not.toHaveBeenCalled();
    await wrapper.get("[data-testid='candidate-query'] input").setValue("Show");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    await flushPromises();
    expect(seriesApi.listCandidates).toHaveBeenCalledWith(
      2,
      { query: "Show", provider: undefined },
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
  });

  it("locks a candidate and invalidates the series cache", async () => {
    const { wrapper, queryClient } = await mountPage("/libraries/3/review?series=2");
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");
    vi.mocked(seriesApi.listCandidates).mockResolvedValue([candidate]);
    await wrapper.get("[data-testid='candidate-query'] input").setValue("Show");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    await flushPromises();
    vi.mocked(seriesApi.matchSeries).mockResolvedValue({ ...low, match_state: "locked", locked: true });
    await wrapper.get("[data-testid='candidate-lock-100']").trigger("click");
    await flushPromises();
    expect(seriesApi.matchSeries).toHaveBeenCalledWith(2, {
      provider: "tmdb",
      subject_id: "100",
      lock: true,
    });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.seriesRoot });
  });

  it("keeps the lock when scraping fails after lock-and-scrape", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    vi.mocked(seriesApi.listCandidates).mockResolvedValue([candidate]);
    vi.mocked(seriesApi.matchSeries).mockResolvedValue({ ...low, match_state: "locked", locked: true });
    vi.mocked(seriesApi.scrapeSeries).mockRejectedValue(new AppError(42201, "元数据源返回错误", 422));
    await wrapper.get("[data-testid='candidate-query'] input").setValue("Show");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    await flushPromises();
    await wrapper.get("[data-testid='candidate-lock-scrape-100']").trigger("click");
    await flushPromises();
    expect(seriesApi.matchSeries).toHaveBeenCalled();
    expect(wrapper.text()).toContain("42201");
    expect(wrapper.text()).toContain("元数据源返回错误");
  });

  it("clears the match after confirmation", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    await wrapper.get("[data-testid='detail-clear']").trigger("click");
    const confirm = document.querySelector<HTMLButtonElement>("[data-testid='confirm-clear']");
    expect(confirm).not.toBeNull();
    confirm!.click();
    await flushPromises();
    expect(seriesApi.clearSeriesMatch).toHaveBeenCalledWith(2);
  });

  it("locks the first candidate with L and scrapes with S", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    vi.mocked(seriesApi.listCandidates).mockResolvedValue([candidate]);
    await wrapper.get("[data-testid='candidate-query'] input").setValue("Show");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    await flushPromises();
    vi.mocked(seriesApi.matchSeries).mockResolvedValue({ ...low, match_state: "locked", locked: true });
    pressKey("l");
    await flushPromises();
    expect(seriesApi.matchSeries).toHaveBeenCalled();
    vi.mocked(seriesApi.scrapeSeries).mockResolvedValue(task);
    pressKey("s");
    await flushPromises();
    expect(seriesApi.scrapeSeries).toHaveBeenCalledWith(2, {});
  });

  it("ignores J/K/L/S while typing", async () => {
    const { wrapper } = await mountPage();
    const input = wrapper.get("[data-testid='review-search'] input");
    await input.trigger("keydown", { key: "j" });
    expect(seriesApi.matchSeries).not.toHaveBeenCalled();
    expect(seriesApi.scrapeSeries).not.toHaveBeenCalled();
  });

  it("moves selection with J and K and updates the URL", async () => {
    const { wrapper, router } = await mountPage();
    // low_confidence 排在前：当前页顺序为 low(id 2) → high(id 1)。
    pressKey("j");
    await flushPromises();
    expect(router.currentRoute.value.query.series).toBe("2");
    pressKey("j");
    await flushPromises();
    expect(router.currentRoute.value.query.series).toBe("1");
    pressKey("k");
    await flushPromises();
    expect(router.currentRoute.value.query.series).toBe("2");
  });

  it("focuses the queue search with / and closes the candidate drawer with Esc", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2", { wide: false });
    await wrapper.get("[data-testid='detail-candidates']").trigger("click");
    expect(document.querySelector("[data-testid='candidate-drawer']")).not.toBeNull();
    pressKey("Escape");
    await flushPromises();
    expect(document.querySelector("[data-testid='candidate-drawer']")).toBeNull();
    pressKey("/");
    await flushPromises();
    expect(document.activeElement).toBe(wrapper.get("[data-testid='review-search'] input").element);
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/component/review-page.spec.ts tests/component/series-detail-panel.spec.ts`

Expected: FAIL — 候选查询与动作未接入。

- [ ] **Step 3: 接入候选查询、动作与抽屉**

- 页面状态：
  - `candidateSearched = ref(false)`、`candidateQuery = ref("")`、`candidateProvider = ref<Provider | null>(null)`、`candidateOpen = ref(false)`；
  - `watch(selectedId, () => { candidateSearched = false; candidateQuery = ""; candidateProvider = null; candidateOpen = false; })`。
- 候选查询：
  - `enabled: computed(() => candidateSearched.value && selectedId.value !== null)`；
  - `queryKey: computed(() => queryKeys.candidates(selectedId.value ?? 0, { query: candidateQuery.value || undefined, provider: candidateProvider.value ?? undefined }))`；
  - `queryFn: ({ signal }) => listCandidates(id, { query: candidateQuery.value || undefined, provider: candidateProvider.value ?? undefined }, { signal })`；
  - `staleTime: 30_000`，`placeholderData: keepPreviousData`，`retry: 1`。
- `onSearch({ query, provider })`：设置 submitted 值、`candidateSearched = true`；不在此处手写请求。候选面板的 `retry` 事件调用当前候选查询的 `refetch()`。
- 锁定 mutation：
  - `lockCandidate(candidate)` → `matchSeries(id, { provider, subject_id, lock: true })`；成功 toast `review.candidateLocked`，失效 `seriesRoot` 与当前 `candidates` key；失败写入候选错误区。
  - `lockAndScrape(candidate)` → 先 `await matchSeries`，成功立即失效 `seriesRoot` 并 toast `review.candidateLocked`，再 `await scrapeSeries(id, {})`；刮削失败时把 `normalizeError` 写入候选错误区（显示 `code + message`，页面同时 toast `review.candidateScrapeFailed`），且不回滚锁定。
  - `manualLock({ provider, subjectId })` → 与 `lockCandidate` 同一 PATCH；失败显示后端 `code + message`。
- 清除匹配：`ConfirmDialog` 标题 / 说明；传 `confirmTestId="confirm-clear"`；成功后失效 `seriesRoot`、关闭详情选择（可选）并 toast。
- 刮削：`scrapeSeries(id, {})`；成功 toast `review.scrapeStarted` 并失效 `tasksRoot`；失败 toast；mutation 处于 pending 时按钮禁用且键盘 `S` 忽略重复触发。
- 忽略 / 取消忽略：成功后失效 `seriesRoot`；已锁定不显示可用的忽略按钮（组件已禁用）。
- 候选渲染：
  - `wide = useMediaQuery("(min-width: 1280px)")`；选中剧集且宽屏时把 `CandidatePanel` 放在第三栏；窄屏放在 `Drawer`（`placement="auto"`），Drawer 默认插槽内包一层 `<div data-testid="candidate-drawer">`（Drawer 内容 teleport 到 body，测试用 `document.querySelector`）；详情「候选」按钮打开抽屉。
  - 页面把 `series`、`candidates`、`loading`、`error`、`searched`、`searchedQuery`、`searchedProvider`、`busySubjectId` 传给面板；面板为每个候选计算 `active`（provider + subject_id 与当前剧集一致）与 `locked`（`active && series.locked`）；面板 emit 直接接到上述动作。
- 键盘：`onMounted` 注册 `window.keydown`，`onBeforeUnmount` 移除。条件：
  - `isEditableTarget(event.target)` 或 `document.querySelector('[role="dialog"],[role="alertdialog"]')` 存在或 `event.metaKey/ctrlKey/altKey` 时，仅允许 `Escape`；`alertdialog` 打开时把 `Escape` 交给 ConfirmDialog，不执行页面动作；
  - `j/k`：`nextSeriesId` 基于排序后的当前页 id；更新 URL 并 `nextTick` 聚焦对应行；
  - `Enter`：`mobileDetail = true`，聚焦详情标题；
  - `l`：取 `candidateResults[0]`，无候选 toast `review.keyboard.noCandidate`；
  - `s`：无 `provider` 时 toast `review.keyboard.unmatched`，否则刮削；
  - `/`：`event.preventDefault()` 后 `queueRef.focusSearch()`；
  - `Escape`：先关候选抽屉，否则若 `mobileDetail` 为 true 则回到队列。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/component/review-page.spec.ts tests/component/series-detail-panel.spec.ts tests/component/candidate-panel.spec.ts`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/pages/ReviewPage.vue frontend/tests/component/review-page.spec.ts
git commit -m "feat(frontend): wire review candidates, actions and keyboard"
```

---

### Task 10：批量串行「锁定并刮削」与整库自动匹配

**Files:**
- Create: `frontend/src/components/media/ReviewBatchStrip.vue`
- Modify: `frontend/src/components/media/SeriesRow.vue`
- Modify: `frontend/src/pages/ReviewPage.vue`
- Test: `frontend/tests/component/review-batch-strip.spec.ts`
- Modify: `frontend/tests/component/review-page.spec.ts`

**Interfaces:**
- `SeriesRow` 新增 props `{ batchSelected?: boolean; batchDisabled?: boolean }`；emit `toggleBatch`；复选框 `data-testid="series-select-{id}"`。
- `ReviewBatchStrip` props `{ items: ReviewBatchItem[]; selectedCount: number; running: boolean }`；emit `start`、`stop`、`clear`。
- 页面：`batchIds = ref<Set<number>>(new Set())`；`batch = useReviewBatch({...})`；`autoMatchOpen`、`autoMatchMutation`。

- [ ] **Step 1: 写失败的批量与自动匹配测试**

`frontend/tests/component/review-batch-strip.spec.ts`：

```ts
import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import ReviewBatchStrip from "@/components/media/ReviewBatchStrip.vue";
import { i18n } from "@/i18n";

describe("ReviewBatchStrip", () => {
  it("shows the selected count, action and stop state", async () => {
    const wrapper = mount(ReviewBatchStrip, {
      props: {
        items: [],
        selectedCount: 3,
        running: false,
      },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("已选 3 / 20");
    await wrapper.get("[data-testid='batch-start']").trigger("click");
    expect(wrapper.emitted("start")).toHaveLength(1);
  });

  it("renders per-item statuses and stop", async () => {
    const wrapper = mount(ReviewBatchStrip, {
      props: {
        items: [
          { seriesId: 1, title: "A", status: "done", locked: true, error: null, skipReason: null },
          { seriesId: 2, title: "B", status: "failed", locked: true, error: null, skipReason: null },
        ],
        selectedCount: 2,
        running: true,
      },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("完成");
    expect(wrapper.text()).toContain("失败");
    await wrapper.get("[data-testid='batch-stop']").trigger("click");
    expect(wrapper.emitted("stop")).toHaveLength(1);
  });
});
```

`review-page.spec.ts` 新增：

```ts
it("selects up to 20 series and starts a serial batch", async () => {
  const { wrapper } = await mountPage();
  await wrapper.get("[data-testid='series-select-1']").setValue(true);
  await wrapper.get("[data-testid='series-select-2']").setValue(true);
  expect(wrapper.text()).toContain("已选 2 / 20");
  vi.mocked(seriesApi.matchSeries).mockResolvedValue({ ...high, locked: true, match_state: "locked" });
  vi.mocked(seriesApi.scrapeSeries).mockResolvedValue(task);
  await wrapper.get("[data-testid='batch-start']").trigger("click");
  await flushPromises();
  expect(seriesApi.matchSeries).toHaveBeenCalledTimes(2);
  expect(seriesApi.scrapeSeries).toHaveBeenCalledTimes(2);
});

it("confirms and starts whole-library auto-match", async () => {
  const { wrapper } = await mountPage();
  await wrapper.get("[data-testid='review-auto-match']").trigger("click");
  expect(document.body.textContent).toContain("已锁定的不会被覆盖");
  vi.mocked(seriesApi.matchLibrary).mockResolvedValue(task);
  const confirm = document.querySelector<HTMLButtonElement>("[data-testid='confirm-auto-match']");
  expect(confirm).not.toBeNull();
  confirm!.click();
  await flushPromises();
  expect(seriesApi.matchLibrary).toHaveBeenCalledWith(3);
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm exec vitest run tests/component/review-batch-strip.spec.ts tests/component/review-page.spec.ts`

Expected: FAIL — 批量条与自动匹配不存在。

- [ ] **Step 3: 实现批量选择与队列条**

- `SeriesRow`：在行按钮旁放独立 `<input type="checkbox">`（`data-testid="series-select-{id}"`，`@click.stop`）；`batchDisabled` 时禁用并 `title` 说明「先锁定匹配」。选中样式与行选中样式区分。
- `ReviewBatchStrip`：显示 `已选 {count} / {max}`；`batch-start` 按钮（无选中或运行中禁用）；`batch-stop`（运行中显示）；`batch-clear`；每项一行「标题 + 状态」；状态文案用 `review.batch*`；`failed` 行显示错误 message；`skipped` 且 `noCurrentMatch` 显示 `review.batchNoMatch`。
- 页面：
  - `batchIds` 只允许 `provider && provider_subject_id` 的剧集；超过 20 toast `review.batchLimit`；切换筛选 / 分页 / 搜索时清空选择。
  - `toggleBatch(id)`、`clearBatch()`。
  - `batch = useReviewBatch({ match: (s) => matchSeries(s.id, { provider: s.provider!, subject_id: s.provider_subject_id!, lock: true }), scrape: (s) => scrapeSeries(s.id, {}) })`；`start` 用当前页中 id 匹配的剧集；结束后失效 `seriesRoot` + `tasksRoot`，toast 汇总（`review.batchSummary`）。
  - 运行中 `stop()` 调用队列的 `stop` 并 toast `review.batchStopped`；运行中禁用「清除选择」与复选框。
  - `batch.clear` 调用 `reset()` 与 `clearBatch()`（仅在未运行时可用）。

- [ ] **Step 4: 实现整库自动匹配**

- 页头加「整库自动匹配」按钮 `data-testid="review-auto-match"`；点击打开 `ConfirmDialog`（`confirmTestId="confirm-auto-match"`），标题 `review.autoMatchTitle`，说明 `review.autoMatchBody`。
- 确认调用 `matchLibrary(id)`；成功 toast `review.autoMatchStarted`，失效 `tasksRoot`，关闭弹窗；全局活动条由 SSE 跟踪，任务完成时既有 `match → seriesRoot` 失效会刷新队列。
- 运行中禁用按钮；失败 toast 后端 message。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && pnpm exec vitest run tests/component/review-batch-strip.spec.ts tests/component/review-page.spec.ts tests/unit/review-batch.spec.ts`

Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/components/media/ReviewBatchStrip.vue frontend/src/components/media/SeriesRow.vue frontend/src/pages/ReviewPage.vue frontend/tests/component/review-batch-strip.spec.ts frontend/tests/component/review-page.spec.ts
git commit -m "feat(frontend): add review batch queue and library auto-match"
```

---

### Task 11：E2E、README 与阶段门禁

**Files:**
- Create: `frontend/tests/e2e/mock-tmdb.mjs`
- Modify: `frontend/tests/e2e/prepare.mjs`
- Modify: `frontend/playwright.config.ts`
- Modify: `frontend/tests/e2e/assets.spec.ts`
- Modify: `frontend/README.md`

**Interfaces:**
- Mock TMDB 监听 `127.0.0.1:5246`，提供 `/health`、`/search/tv`、`/tv/{id}`、`/tv/{id}/season/{n}`、`/tv/{id}/aggregate_credits`。
- 后端 E2E 环境变量：`MS_TMDB_API_KEY=e2e-tmdb`、`MS_TMDB_BASE_URL=http://127.0.0.1:5246`、`MS_TMDB_IMAGE_BASE_URL=http://127.0.0.1:5246/img/`。

- [ ] **Step 1: 写 mock TMDB 与 fixture**

- `prepare.mjs` 改为创建两个剧集目录，并删除原来的根目录单文件 fixture（避免扫描出第三个剧集）：
  - `media/Show/Season 01/Show.S01E01.mkv`
  - `media/Show/Season 01/Show.S01E02.mkv`
  - `media/Second Show/Season 01/Second.Show.S01E01.mkv`
- `mock-tmdb.mjs`：
  - `GET /health` → `{ ok: true }`；
  - `GET /search/tv?query=...` → `Show` 返回 `[ { id: 100, name: "Show", original_name: "Show", first_air_date: "2020-01-01", overview: "Show overview", popularity: 10, vote_average: 8.1, poster_path: null } ]`；`Second` 返回 `id: 101, name: "Second Show"`；
  - `GET /tv/100` 与 `/tv/101` → 详情（1 季、1–2 集、`external_ids: {}`、`seasons: [{ id, season_number: 1, name: "Season 1" }]`）；
  - `GET /tv/{id}/season/1` → 对应集；
  - `GET /tv/{id}/aggregate_credits` → `{ cast: [] }`；
  - 未知路径 404；忽略 API key。
- `playwright.config.ts`：在 `webServer` 数组最前面增加 `mock-tmdb`（`node tests/e2e/mock-tmdb.mjs`，探活 `http://127.0.0.1:5246/health`），确保后端启动时 mock 已就绪；后端命令改为在 `cd ../backend &&` 之后、`uv run uvicorn` 之前逐项赋环境变量，例如 `cd ../backend && MS_TMDB_API_KEY=e2e-tmdb MS_TMDB_BASE_URL=http://127.0.0.1:5246 MS_TMDB_IMAGE_BASE_URL=http://127.0.0.1:5246/img/ uv run uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8080`。不能把变量写在 `cd` 前面，否则只作用于 `cd`。

- [ ] **Step 2: 扩展 E2E 流程**

在 `assets.spec.ts` 现有第 9 步（扫描 → 任务中心）完成之后、SSE 断线步骤之前追加以下桌面流程；375px 断言可并入现有第 11 步或紧随其后：

1. 访问 `/review`；若出现媒体库选择器，点击「E2E 剧集库」的「进入审核」；等待 URL 匹配 `/libraries/\d+/review`。
2. 断言队列默认「未匹配」显示两部剧集；点击「整库自动匹配」，确认弹窗包含「已锁定的不会被覆盖」；确认后点击「已匹配」筛选，等待两部剧集出现在队列中（SSE / 任务完成会失效 `seriesRoot`）。
3. 在「已匹配」筛选下勾选两部剧集，点击「锁定并刮削选中项」；等待每项出现「完成」（或明确的失败原因），断言没有横向滚动。批量结束后两部剧集进入「已锁定」。
4. 切到「已锁定」筛选，选择 `Show` 行；详情显示解析标题与匹配行；切到「文件」标签，断言 `Show.S01E01.mkv` 与 `Show.S01E02.mkv` 真实出现。
5. 在候选区搜索；等待候选卡并断言当前候选显示「已锁定」（批量已锁定同一匹配）；点击详情「刮削」创建任务，断言 toast「刮削任务已创建」；刷新页面，URL 仍保留 `state=locked&series=...`，详情显示「已锁定」。
6. 375px：打开审核页，断言无横向滚动；点击剧集行，详情出现；点击「返回队列」，队列重新出现。

- [ ] **Step 3: 更新 README**

- 标题改为「前端（阶段 3）」。
- 开发说明加入：审核入口 `/review`、`/libraries/:id/review`；队列筛选、候选搜索、锁定 / 清除 / 刮削、文件列表、键盘 `J/K/Enter/L/S`、批量串行队列与整库自动匹配。
- E2E 说明加入 mock TMDB 与阶段 3 流程。
- 「阶段 0–3 范围」与「后续阶段」更新：阶段 4 计划、阶段 5 设置与收尾。

- [ ] **Step 4: 运行完整门禁**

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

- [ ] **Step 5: 提交**

```bash
git add frontend/tests/e2e/mock-tmdb.mjs frontend/tests/e2e/prepare.mjs frontend/playwright.config.ts frontend/tests/e2e/assets.spec.ts frontend/README.md
git commit -m "test(frontend): add stage 3 e2e and docs"
```

---

## 完成定义

- `/review` 能选择媒体库；`/libraries/:id/review` 三栏布局在 ≥1280px 生效，1024–1279px 为两栏 + 候选抽屉，<960px 为队列 / 详情切换 + 候选底部抽屉。
- 队列按五个状态筛选并显示计数；筛选、搜索、分页与当前剧集写入 URL，刷新 / 后退可恢复；切换筛选重置页码与选中。
- 候选首次不请求；搜索、重试、手动 ID 锁定、锁定并刮削、清除匹配、忽略 / 取消忽略均调用真实接口并正确失效缓存。
- 锁定后无需手动刷新即可看到列表与详情状态变化；刮削任务创建后出现在全局活动条，任务完成由 SSE 失效 `seriesRoot`。
- 文件列表只展示 `GET /series/{id}/files` 的真实行；缺失字段显示「—」。
- 键盘 `J/K/Enter/L/S`、`/`、`Esc` 可用；输入框中不触发页面动作；焦点可见。
- 批量队列最多 20 项、串行、可停止、能显示每项状态；停止不取消已提交请求；一项失败不阻断后续。
- 整库自动匹配经过确认，文案说明不会覆盖已锁定匹配。
- 只读媒体库可审核 / 锁定 / 刮削；不显示执行 / 撤销 / 生成计划入口。
- E2E 覆盖审核流程与 375px 无横向滚动；README 与质量门禁更新。

## 后续计划（本计划不实现）

- 阶段 4：执行计划列表 / 详情、账本、确认 / 执行 / 撤销、只读禁执行；详情栏补「去生成执行计划」入口。
- 阶段 5：设置页、缓存清理、健康检查、axe 全量扫描、视觉基线、命令面板（⌘K）与移动端底部工作栏重构。
- 后端 P2：批量刮削 / 批量匹配接口；届时可把前端串行队列替换为单个批量任务，但保留逐项状态。
