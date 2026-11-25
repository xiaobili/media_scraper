# 前端阶段 1：媒体源端点与媒体库 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付阶段 1 的“资产”闭环：媒体源端点列表 / 新建 / 编辑 / 测试连接 / 写入预检 / 删除，媒体库列表 / 三步创建向导 / 详情概览 / 元数据编辑 / 删除，并让只读状态与根路径冲突在界面上可读、可定位。

**Architecture:** 在已合并的阶段 0 上继续使用同源 SPA、Vue Router、TanStack Query、Pinia 与 openapi-fetch。服务端数据全部走 Query；表单与松散 JSON 字段用 Zod 做运行时校验；Drawer / 确认弹窗用 Reka UI 的无头原语；简单选择与分段控件用原生 `select` / radio 保证测试与键盘行为稳定。阶段 1 不展示扫描、匹配、计划按钮，避免假能力。

**Tech Stack:** 阶段 0 的 Vue 3.5.46 / Vue Router 5.5.1 / Pinia 4.1.0 / @tanstack/vue-query 5.108.4 / openapi-fetch 0.17.0 / vue-i18n 11.4.23 / Vite 8.3.8 / TypeScript 5.9.3 / Vitest 5.1.1，新增 zod 4.6.7、reka-ui 2.11.0、@playwright/test 1.65.1。

**Spec:** [`docs/frontend-design.md`](../../frontend-design.md) v1.0（已批准，§13 D1–D8）；本计划只覆盖 §11 的**阶段 1**，页面事实来自 §5.4–§5.6。

---

## 全局约束

- 同源部署；`credentials: "same-origin"`；CSRF Token 只在内存，写请求由阶段 0 的客户端中间件注入。
- 所有服务端数据用 TanStack Query；`GET /sources`、`GET /libraries` 返回数组，不分页；最近任务/计划用 `page_size` 限制。
- 响应先解包 `{code,data}`，再用 Zod 校验松散字段；解析失败抛 `AppError(50001, "服务器返回了无法识别的数据")`，不白屏。
- 只读判定直接使用 `LibraryOut.effective_writable` 与 `read_only_reason`；源端点使用 `SourceOut.writable`、`capabilities.reason`、`last_error`。
- 错误码文案复用 `src/i18n/errors.ts` 与 `errors.*`；40902 额外列出本地比对的冲突媒体库。
- 所有前端编写的用户可见文案走 `vue-i18n` 的 `zh-CN` key；术语按 GLOSSARY：媒体源端点、媒体库、基础目录、根路径、写入预检、只读媒体库。后端返回的 `message`（连接结果、校验原因）作为数据原样展示，不要求翻译。
- 阶段 1 不显示扫描 / 自动匹配 / 生成计划按钮；不伪造后端能力。扫描入口在阶段 2。
- 表单：标签在上、错误在字段下方、路径等宽、`inputmode` 用于数字；Drawer 焦点陷阱与 Esc 由 Reka UI 提供；危险操作不默认聚焦确认。
- 测试：Vitest + Vue Test Utils 覆盖单元/组件；Playwright 首个 E2E 覆盖本地源 + 可写/只读 OpenList 假端点；覆盖率沿用阶段 0 阈值（整体 ≥ 80%，行/函数 ≥ 80%，分支 ≥ 70%）。
- 依赖必须满足 pnpm 12 的 `minimumReleaseAge`（1 天）供应链策略；已核对：zod 4.6.7、reka-ui 2.11.0、@playwright/test 1.65.1 均早于策略截止。
- 入口 JS gzip < 250KB；路由级代码分割；新页面不阻塞首屏。

## Review Focus

以下五类是 spec 暗示、但很容易在阶段 1 做错或漏测的输入；每条都在对应任务的测试里钉住。

1. **根路径重叠（40902）**：同一端点上的祖先/后代/相同路径必须被识别，兄弟路径与不同端点不能误报；冲突列表要能定位到具体媒体库。测试在 Task 1（`pathOverlaps` / `findRootConflicts`）与 Task 9（向导冲突与 40902）。
2. **编辑源端点时的秘密字段**：Token / 密码留空表示“不修改”，更新 payload 必须省略空秘密，不能把空字符串写回；切换认证方式时要按新方式校验。测试在 Task 1（payload）与 Task 5（表单）。
3. **只读传播**：本地或 OpenList 预检失败后，源端点状态、媒体库列表与详情必须一致显示只读及原因；不能只看 `library.writable`。测试在 Task 4、Task 7、Task 10 与 Task 12（只读 OpenList 假端点）。
4. **删除被引用的源端点**：对话框必须先列出引用该端点的媒体库并禁用删除；后端 40901 也要显示为可读原因。测试在 Task 7 与 Task 12。
5. **40001 字段级错误**：本地基础目录不存在、OpenList URL 非 http(s) 时，错误要落在对应字段下方，而不是只显示一条表单级错误。测试在 Task 5。

## 阶段 1 切片（实现调用）

- **包含**：源端点列表 / 新建 / 编辑 / 测试 / 预检 / 删除；媒体库列表 / 三步向导 / 详情概览（统计、只读说明、最近任务 5 条、最近计划 3 条）/ 元数据编辑 / 删除；`/sources`、`/libraries`、`/libraries/new`、`/libraries/:id` 路由；导航“资产”分组；Zod、Reka UI、Playwright。
- **不包含**：媒体库的剧集 / 排除规则 / 命名模板 / 计划 / 危险区标签页，扫描、匹配、计划动作，任务中心、计划中心、设置页、审核台；axe 全量扫描与视觉基线（阶段 5）。
- **Reka UI 使用范围**：Drawer 与危险确认弹窗使用 Reka UI（焦点陷阱 / Esc / 遮罩）；表单的简单选择与分段控件使用原生 `select` 与 radio，以保证键盘、屏幕阅读器与 jsdom 测试稳定。若后续需要自定义弹出层，可在不改接口的前提下替换。
- **向导第 3 步**：只编辑默认元数据源、回退链、语言、自动执行（标注预留）；排除规则与命名模板使用库默认值，不在此阶段编辑。
- **详情页动作**：阶段 1 只显示“编辑”“删除”；扫描 / 匹配 / 计划入口等阶段 2–4 再加入。创建成功后提示“媒体库已创建”，不显示不可用的扫描按钮。

## 文件结构

```text
frontend/
├── playwright.config.ts
├── src/
│   ├── api/
│   │   ├── libraries.ts
│   │   ├── plans.ts
│   │   ├── query-keys.ts
│   │   ├── sources.ts
│   │   └── tasks.ts
│   ├── domain/
│   │   ├── library.ts
│   │   ├── source.ts
│   │   └── source-status.ts
│   ├── lib/
│   │   ├── format.ts
│   │   ├── labels.ts
│   │   └── paths.ts
│   ├── components/
│   │   ├── base/
│   │   │   ├── CapabilityChips.vue
│   │   │   ├── ConfirmDialog.vue
│   │   │   ├── Drawer.vue
│   │   │   ├── EmptyState.vue
│   │   │   ├── ErrorState.vue
│   │   │   ├── PathText.vue
│   │   │   ├── ReadOnlyBadge.vue
│   │   │   ├── RelativeTime.vue
│   │   │   ├── SegmentedControl.vue
│   │   │   ├── StatusBadge.vue
│   │   │   ├── ToastHost.vue
│   │   │   └── SourceStatus.vue
│   │   ├── libraries/
│   │   │   └── LibrarySettingsDrawer.vue
│   │   └── sources/
│   │       ├── PreflightDialog.vue
│   │       └── SourceFormDrawer.vue
│   ├── pages/
│   │   ├── LibrariesPage.vue
│   │   ├── LibraryDetailPage.vue
│   │   ├── LibraryWizardPage.vue
│   │   └── SourcesPage.vue
│   └── stores/
│       └── toast.ts
└── tests/
    ├── component/
    │   ├── confirm-dialog.spec.ts
    │   ├── drawer.spec.ts
    │   ├── empty-error-state.spec.ts
    │   ├── libraries-page.spec.ts
    │   ├── library-detail-page.spec.ts
    │   ├── library-wizard-page.spec.ts
    │   ├── path-text.spec.ts
    │   ├── preflight-dialog.spec.ts
    │   ├── segmented-control.spec.ts
    │   ├── source-form-drawer.spec.ts
    │   ├── sources-page.spec.ts
    │   ├── status-components.spec.ts
    │   └── toast.spec.ts
    ├── e2e/
    │   ├── assets.spec.ts
    │   ├── mock-openlist.mjs
    │   └── prepare.mjs
    └── unit/
        ├── api-libraries.spec.ts
        ├── api-query-keys.spec.ts
        ├── api-recent.spec.ts
        ├── api-sources.spec.ts
        ├── domain-library.spec.ts
        ├── domain-source.spec.ts
        ├── format.spec.ts
        ├── i18n-stage1.spec.ts
        ├── labels.spec.ts
        └── paths.spec.ts
```

---

### Task 1：依赖、领域 schema、路径/格式化/标签基础

**Files:**
- Modify: `frontend/package.json`（新增 `zod`、`reka-ui`）
- Modify: `frontend/src/i18n/zh-CN.json`（阶段 1 文案）
- Create: `frontend/src/domain/source.ts`
- Create: `frontend/src/domain/library.ts`
- Create: `frontend/src/domain/source-status.ts`
- Create: `frontend/src/lib/paths.ts`
- Create: `frontend/src/lib/format.ts`
- Create: `frontend/src/lib/labels.ts`
- Test: `frontend/tests/unit/domain-source.spec.ts`
- Test: `frontend/tests/unit/domain-library.spec.ts`
- Test: `frontend/tests/unit/paths.spec.ts`
- Test: `frontend/tests/unit/format.spec.ts`
- Test: `frontend/tests/unit/labels.spec.ts`
- Test: `frontend/tests/unit/i18n-stage1.spec.ts`

**Interfaces:**
- Consumes: 生成的 `components["schemas"]["SourceOut"]`、`LibraryOut` 等类型；阶段 0 的 `i18n`。
- Produces:
  - `type Source`, `type Library`, `type MediaType`, `type Provider`, `type SourceForm`, `type LibraryForm`；
  - `sourceSchema`, `librarySchema`（Zod）；
  - `createSourceFormSchema(options: { editing: boolean; originalAuthMode?: "token" | "password" | null })`；编辑时切换认证方式必须提供新凭据；
  - `toSourcePayload(values, source?: Source): SourceCreate | SourceUpdate`；
  - `libraryFormSchema`；
  - `defaultProviderFor(mediaType)`, `defaultFallbackFor(mediaType)`；
  - `fallbackFromChoice(choice)`, `choiceFromFallback(fallback)`；
  - `toLibraryCreate(values: LibraryForm): LibraryCreate`；
  - `findRootConflicts(rootPath, endpointId, libraries, excludeId?): Library[]`；
  - `normalizePosixPath(path)`, `pathOverlaps(a, b): boolean`；
  - `type RelativeTime = { key: "relative.justNow" } | { key: "relative.minutes" | "relative.hours" | "relative.days"; count: number } | { key: "relative.date"; ms: number } | { key: "relative.never" }`；
  - `relativeTime(ms: number | null, now?: number): RelativeTime`, `formatDateTime(ms)`, `formatCount(n)`, `middleTruncate(path, max): string`；
  - `mediaTypeLabelKey`, `sourceTypeLabelKey`, `providerLabelKey`, `taskTypeLabelKey`, `taskStatusLabelKey`, `planStatusLabelKey`, `toneForTaskStatus`, `toneForPlanStatus`；
  - `sourceStatus(source): { state: "writable" | "readOnly" | "untested" | "error"; labelKey: string; detail?: string }`。

- [ ] **Step 1: 添加依赖并安装**

在 `frontend/package.json` 的 `dependencies` 增加：

```json
"reka-ui": "2.11.0",
"zod": "4.6.7"
```

Run: `cd frontend && pnpm install`
Expected: `pnpm-lock.yaml` 更新；无 peer/供应链策略错误。

- [ ] **Step 2: 扩展 `zh-CN.json`**

在现有命名空间上追加以下 key（不要改变阶段 0 已有值；未列出的页面文案在对应任务中补）：

```json
{
  "nav": { "libraries": "媒体库", "sources": "媒体源端点" },
  "common": {
    "actions": "操作",
    "save": "保存",
    "saving": "保存中",
    "delete": "删除",
    "edit": "编辑",
    "refresh": "刷新",
    "create": "创建",
    "creating": "创建中",
    "back": "返回",
    "next": "下一步",
    "previous": "上一步",
    "yes": "是",
    "no": "否",
    "writable": "可写",
    "readOnly": "只读",
    "never": "从未"
  },
  "relative": {
    "justNow": "刚刚",
    "minutes": "{count} 分钟前",
    "hours": "{count} 小时前",
    "days": "{count} 天前",
    "never": "从未"
  },
  "mediaType": { "tv": "电视剧", "anime": "动漫", "movie": "电影" },
  "provider": { "tmdb": "TMDB", "bangumi": "Bangumi" },
  "source": {
    "title": "媒体源端点",
    "description": "本地目录或 OpenList 实例。先验证连接与可写性，再创建媒体库。",
    "add": "添加媒体源端点",
    "createTitle": "新建媒体源端点",
    "editTitle": "编辑媒体源端点",
    "emptyTitle": "还没有媒体源端点",
    "emptyBody": "先添加一个本地目录或 OpenList 实例，然后创建媒体库。",
    "name": "名称",
    "type": "类型",
    "typeLocal": "本地目录",
    "typeOpenlist": "OpenList",
    "basePath": "基础目录",
    "basePathHint": "所有媒体库根路径必须位于此目录内。",
    "baseUrl": "Base URL",
    "authMode": "认证方式",
    "authToken": "Token",
    "authPassword": "用户名 / 密码",
    "username": "用户名",
    "password": "密码",
    "secretConfigured": "已配置",
    "secretKeepHint": "留空表示不修改",
    "testConnection": "测试连接",
    "refresh": "刷新全部状态",
    "preflight": "写入预检",
    "preflightTitle": "写入预检",
    "preflightPath": "预检路径",
    "preflightHint": "默认使用基础目录；也可以选择引用该端点的媒体库根路径。",
    "preflightRun": "开始预检",
    "capabilities": "能力",
    "canList": "列出",
    "canWrite": "写",
    "canUpload": "上传",
    "driver": "驱动",
    "lastChecked": "最后检测",
    "neverChecked": "未检测",
    "deleteTitle": "删除媒体源端点",
    "deleteConfirm": "删除这个媒体源端点？",
    "deleteBody": "将删除端点配置；媒体文件不会被删除。",
    "deleteReferenced": "以下媒体库正在使用该端点，先迁移或删除它们：",
    "created": "媒体源端点已创建",
    "updated": "媒体源端点已更新",
    "deleted": "媒体源端点已删除",
    "refreshed": "状态已刷新",
    "refreshPartial": "{count} 个端点连接失败",
    "status": {
      "writable": "可写",
      "readOnly": "只读",
      "untested": "未检测",
      "error": "连接失败",
      "noPreflight": "未通过写入预检",
      "connected": "已连接"
    }
  },
  "library": {
    "title": "媒体库",
    "description": "一个媒体库绑定一个源端点、一个根路径和一种媒体类型。",
    "add": "创建媒体库",
    "emptyTitle": "还没有媒体库",
    "emptyBody": "先添加媒体源端点，再创建媒体库。",
    "name": "名称",
    "mediaType": "媒体类型",
    "source": "媒体源端点",
    "rootPath": "根路径",
    "rootPathHint": "路径必须位于源端点的基础目录内。",
    "defaultProvider": "默认元数据源",
    "fallback": "回退链",
    "fallbackNone": "无",
    "fallbackBangumiTmdb": "Bangumi → TMDB",
    "language": "语言",
    "autoExecute": "自动执行",
    "autoExecuteNote": "预留；当前版本生成计划后不会自动执行。",
    "useDefaultsNote": "排除规则与命名模板使用库默认值；编辑入口在后续阶段提供。",
    "lastScan": "上次扫描",
    "neverScanned": "从未扫描",
    "overview": "概览",
    "stats": {
      "series": "剧集",
      "episodes": "单集",
      "unrecognized": "未识别",
      "reviewPending": "待审核",
      "missingFiles": "缺失文件"
    },
    "recentTasks": "最近任务",
    "recentPlans": "最近计划",
    "noTasks": "本库还没有任务。扫描入口将在阶段 2 提供。",
    "noPlans": "本库还没有执行计划。",
    "detailTitle": "媒体库详情",
    "createTitle": "创建媒体库",
    "stepBasic": "基本信息",
    "stepSource": "源与路径",
    "stepMetadata": "元数据与模板",
    "rootConflictTitle": "根路径与已有媒体库重叠",
    "rootConflictBody": "以下媒体库使用重叠的根路径：",
    "created": "媒体库已创建",
    "updated": "媒体库已更新",
    "deleted": "媒体库已删除",
    "deleteTitle": "删除媒体库",
    "deleteBody": "将删除索引与配置；媒体文件不会被删除。",
    "deleteNamePrompt": "输入库名以确认删除：",
    "readOnlyTitle": "只读媒体库",
    "readOnlyBody": "该库只能扫描、匹配与生成计划，不能执行写入。"
  },
  "validation": {
    "nameRequired": "请输入名称。",
    "nameTooLong": "名称最多 128 个字符。",
    "pathRequired": "请输入路径。",
    "pathAbsolute": "路径必须以 / 开头。",
    "pathIllegal": "路径不能包含 ..、反斜杠或空字节。",
    "urlRequired": "请输入 Base URL。",
    "urlHttp": "地址必须是以 http:// 或 https:// 开头的 URL。",
    "authModeRequired": "请选择认证方式。",
    "tokenRequired": "请输入 Token。",
    "usernameRequired": "请输入用户名。",
    "passwordRequired": "请输入密码。",
    "endpointRequired": "请选择媒体源端点。",
    "mediaTypeRequired": "请选择媒体类型。",
    "languageRequired": "请输入语言。",
    "secretRequired": "新建时该凭据不能为空。"
  },
  "taskType": { "scan": "扫描", "match": "匹配", "scrape": "刮削", "plan": "生成计划", "execute": "执行计划", "undo": "撤销", "cleanup": "清理" },
  "taskStatus": { "pending": "等待中", "running": "进行中", "succeeded": "已完成", "partial": "部分成功", "failed": "失败", "canceled": "已取消", "interrupted": "已中断" },
  "planStatus": { "draft": "草稿", "confirmed": "已确认", "executing": "执行中", "completed": "已完成", "partial": "部分成功", "failed": "失败", "canceled": "已取消", "undoing": "撤销中", "undone": "已撤销", "partially_undone": "部分撤销" },
  "planMode": { "rename_in_place": "原地重命名", "archive": "整理归档" }
}
```

- [ ] **Step 3: 写失败的领域与工具测试**

`frontend/tests/unit/paths.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { normalizePosixPath, pathOverlaps } from "@/lib/paths";

describe("paths", () => {
  it("normalizes dot segments and trailing slashes", () => {
    expect(normalizePosixPath("/media/tv/")).toBe("/media/tv");
    expect(normalizePosixPath("/media/./tv")).toBe("/media/tv");
    expect(normalizePosixPath("/")).toBe("/");
  });

  it("rejects parent traversal, backslashes and relative paths", () => {
    expect(() => normalizePosixPath("/media/tv/../movies")).toThrow();
    expect(() => normalizePosixPath("/media\\tv")).toThrow();
    expect(() => normalizePosixPath("media/tv")).toThrow();
  });

  it.each([
    ["/media/tv", "/media/tv/season", true],
    ["/media/tv/season", "/media/tv", true],
    ["/media/tv", "/media/tv", true],
    ["/media/tv", "/media/tv2", false],
    ["/", "/media", true],
  ])("%s overlaps %s -> %s", (a, b, expected) => {
    expect(pathOverlaps(a, b)).toBe(expected);
  });
});
```

`frontend/tests/unit/domain-source.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import {
  createSourceFormSchema,
  sourceSchema,
  toSourcePayload,
  type SourceForm,
} from "@/domain/source";

const source = {
  id: 1,
  name: "本地 NAS",
  type: "local",
  base_path: "/srv/media",
  base_url: null,
  auth_mode: null,
  username: null,
  capabilities: {
    can_list: true,
    can_write: true,
    can_upload: true,
    driver: "local",
    checked_at_ms: 1,
    reason: null,
  },
  writable: true,
  last_checked_at_ms: 1,
  last_error: null,
  created_at_ms: 1,
  updated_at_ms: 1,
};

const form = (patch: Partial<SourceForm> = {}): SourceForm => ({
  name: "OpenList 主",
  type: "openlist",
  base_path: null,
  base_url: "http://127.0.0.1:5244",
  auth_mode: "token",
  username: null,
  token: "secret",
  password: null,
  ...patch,
});

describe("source schema", () => {
  it("parses a valid source response", () => {
    expect(sourceSchema.parse(source)).toMatchObject({ name: "本地 NAS", writable: true });
  });

  it("rejects a malformed response", () => {
    expect(() => sourceSchema.parse({ ...source, capabilities: null })).toThrow();
  });
});

describe("source form", () => {
  it("requires base_path for local sources", () => {
    const result = createSourceFormSchema({ editing: false }).safeParse(
      form({ type: "local", base_path: "", base_url: null, auth_mode: null, token: null }),
    );
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.path).toEqual(["base_path"]);
  });

  it("requires a token only when creating a token-mode OpenList source", () => {
    expect(createSourceFormSchema({ editing: false }).safeParse(form({ token: "" })).success).toBe(false);
    expect(createSourceFormSchema({ editing: true }).safeParse(form({ token: "" })).success).toBe(true);
  });

  it("rejects parent traversal in base_path", () => {
    const result = createSourceFormSchema({ editing: false }).safeParse(
      form({ type: "local", base_path: "/srv/../etc", base_url: null, auth_mode: null, token: null }),
    );
    expect(result.success).toBe(false);
  });

  it("rejects a non-http OpenList URL", () => {
    const result = createSourceFormSchema({ editing: false }).safeParse(form({ base_url: "ftp://x" }));
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.path).toEqual(["base_url"]);
  });

  it("requires a new secret when the auth mode changes", () => {
    const result = createSourceFormSchema({ editing: true, originalAuthMode: "token" }).safeParse(
      form({ auth_mode: "password", token: "", username: "admin", password: "" }),
    );
    expect(result.success).toBe(false);
    expect(result.error?.issues.some((issue) => issue.path[0] === "password")).toBe(true);
  });

  it("omits empty secrets from an update payload", () => {
    const payload = toSourcePayload(form({ token: "", password: "" }), {
      ...source,
      type: "openlist",
      base_path: null,
      base_url: "http://127.0.0.1:5244",
      auth_mode: "token",
      username: null,
    } as never);
    expect(payload).not.toHaveProperty("token");
    expect(payload).not.toHaveProperty("password");
  });
});
```

`frontend/tests/unit/domain-library.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import {
  choiceFromFallback,
  defaultFallbackFor,
  defaultProviderFor,
  fallbackFromChoice,
  findRootConflicts,
  librarySchema,
  type Library,
} from "@/domain/library";

const library = {
  id: 1,
  name: "剧集库",
  endpoint_id: 1,
  root_path: "/media/tv",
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
  stats: { series: 0, episodes: 0, unrecognized: 0, review_pending: 0, missing_files: 0 },
  last_scan_at_ms: null,
  created_at_ms: 1,
  updated_at_ms: 1,
} as const;

describe("library schema", () => {
  it("parses a valid library and defaults missing stats", () => {
    const { stats: _stats, ...withoutStats } = library;
    expect(librarySchema.parse(withoutStats).stats).toEqual({
      series: 0,
      episodes: 0,
      unrecognized: 0,
      review_pending: 0,
      missing_files: 0,
    });
  });
});

describe("provider defaults", () => {
  it("uses Bangumi for anime and TMDB elsewhere", () => {
    expect(defaultProviderFor("anime")).toBe("bangumi");
    expect(defaultProviderFor("tv")).toBe("tmdb");
    expect(defaultProviderFor("movie")).toBe("tmdb");
    expect(defaultFallbackFor("anime")).toEqual(["bangumi", "tmdb"]);
    expect(defaultFallbackFor("tv")).toEqual([]);
  });

  it("maps fallback choices both ways", () => {
    expect(fallbackFromChoice("bangumi_tmdb")).toEqual(["bangumi", "tmdb"]);
    expect(fallbackFromChoice("none")).toEqual([]);
    expect(choiceFromFallback(["bangumi", "tmdb"])).toBe("bangumi_tmdb");
    expect(choiceFromFallback([])).toBe("none");
  });
});

describe("root conflicts", () => {
  it("finds ancestor, descendant and equal roots on the same endpoint", () => {
    const libraries = [library as Library, { ...library, id: 2, root_path: "/media/tv2" } as Library];
    expect(findRootConflicts("/media/tv/season", 1, libraries).map((item) => item.id)).toEqual([1]);
    expect(findRootConflicts("/media", 1, libraries).map((item) => item.id)).toEqual([1, 2]);
    expect(findRootConflicts("/media/tv2", 1, libraries).map((item) => item.id)).toEqual([2]);
  });

  it("ignores other endpoints and the edited library", () => {
    expect(findRootConflicts("/media/tv", 2, [library as Library])).toEqual([]);
    expect(findRootConflicts("/media/tv", 1, [library as Library], 1)).toEqual([]);
  });
});
```

`frontend/tests/unit/format.spec.ts` 与 `labels.spec.ts` 覆盖：

| 文件 | 用例 | 断言 |
| --- | --- | --- |
| `format.spec.ts` | 30 秒内 | `relativeTime(now - 30_000, now)` = `{ key: "relative.justNow" }` |
| | 5 分钟 | `{ key: "relative.minutes", count: 5 }` |
| | 2 小时 | `{ key: "relative.hours", count: 2 }` |
| | 3 天 | `{ key: "relative.days", count: 3 }` |
| | 更早 | `{ key: "relative.date", ms }`，组件用 `formatDateTime(ms)` |
| | `null` | `{ key: "relative.never" }` |
| | 中间截断 | `middleTruncate("/a/very/long/file.mkv", 20)` 含 `…`、以 `.mkv` 结尾、以 `/a/` 开头 |
| | 数字 | `formatCount(51204)` = `new Intl.NumberFormat("zh-CN").format(51204)` |
| `labels.spec.ts` | 媒体/源/任务/计划 | 返回精确 i18n key，例如 `mediaTypeLabelKey("anime") === "mediaType.anime"` |
| | 任务/计划语义色 | `toneForTaskStatus("failed") === "danger"`、`"succeeded" === "success"`、`"running" === "info"`、`"pending" === "muted"` |
| | 源状态 | `sourceStatus` 对 `last_error` / `writable` / `last_checked_at_ms=null` / 已检测未预检 返回 `error` / `writable` / `untested` / `readOnly`，detail 优先 `capabilities.reason` |

`frontend/tests/unit/i18n-stage1.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";

const t = (key: string): string => (i18n.global.te(key) ? i18n.global.t(key) : key);

describe("stage 1 copy", () => {
  it("defines every stage 1 key", () => {
    for (const key of [
      "nav.libraries",
      "nav.sources",
      "mediaType.tv",
      "mediaType.anime",
      "mediaType.movie",
      "source.title",
      "source.add",
      "source.preflightTitle",
      "source.status.writable",
      "source.status.readOnly",
      "source.status.untested",
      "source.status.error",
      "library.title",
      "library.add",
      "library.stepBasic",
      "library.stepSource",
      "library.stepMetadata",
      "library.stats.series",
      "library.recentTasks",
      "validation.pathAbsolute",
      "taskStatus.failed",
      "planStatus.completed",
      "relative.minutes",
    ]) {
      expect(t(key), key).not.toBe(key);
    }
  });
});
```

- [ ] **Step 4: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/domain-source.spec.ts tests/unit/domain-library.spec.ts tests/unit/paths.spec.ts tests/unit/format.spec.ts tests/unit/labels.spec.ts tests/unit/i18n-stage1.spec.ts`
Expected: FAIL，缺少 `@/domain/...` 与 `@/lib/...`。

- [ ] **Step 5: 实现 `src/lib/paths.ts` 与 `src/lib/format.ts`**

实现要求：
- `normalizePosixPath`：与后端 `normalize_path` 对齐：要求前导 `/`，拒绝 `..`、反斜杠、NUL 与相对路径；丢弃空段与 `.`；返回 `/` 或 `/a/b`。
- `pathOverlaps`：两边 normalize 后，相等，或一方以另一方 + `/` 开头；无效路径抛错（调用方先做表单校验）。
- `relativeTime(ms, now?)` 返回 `RelativeTime` 对象（key + count/ms），不返回中文；组件负责 `t` 与日期格式化。`null`/`0` -> `relative.never`；< 60 秒 -> `justNow`；< 60 分钟 -> `minutes`；< 24 小时 -> `hours`；< 7 天 -> `days`；否则 `date` + `ms`。
- `formatDateTime(ms)` 用 `Intl.DateTimeFormat("zh-CN", { dateStyle: "medium", timeStyle: "short" })`；`formatCount(n)` 用 `Intl.NumberFormat("zh-CN")`；`middleTruncate` 保留开头与结尾、优先保留扩展名。

- [ ] **Step 6: 实现领域 schema 与标签**

实现要求：
- `source.ts` / `library.ts` 的 Zod schema 用 `z.looseObject`（Zod 4；`.passthrough()` 已废弃）保留未知字段；`sourceSchema` 按 OpenAPI 必填字段；`librarySchema` 的 `stats` 每个字段 `.default(0)`、整体 `.default({})`，`effective_writable` 默认 false，`read_only_reason` 默认 null。
- `createSourceFormSchema({ editing, originalAuthMode })` 用 `superRefine`；错误 message 是 i18n key；编辑时 secrets 可空，但 `auth_mode` 与 `originalAuthMode` 不同时新凭据必填。
- `toSourcePayload` 返回 `SourceCreate`/`SourceUpdate`：create 带 `type`，update 不带；local 只带 `name`/`base_path`；OpenList 带 `name`/`base_url`/`auth_mode`/`username`，非空 secret 才带。
- `libraryFormSchema` 校验 name、media_type、endpoint_id（原生 select 的字符串用 `z.coerce.number().int().positive()`）、root_path（`/` 开头，且拒绝 `..`、反斜杠、NUL）、language、provider、fallback、auto_execute；`toLibraryCreate` 映射到 `LibraryCreate`。
- `defaultProviderFor`/`defaultFallbackFor`/`fallbackFromChoice`/`choiceFromFallback` 按设计默认；`findRootConflicts` 过滤 endpoint 与 excludeId，用 `pathOverlaps`。
- `sourceStatus` 优先级：`last_error` -> error；`writable` -> writable；`last_checked_at_ms === null` -> untested；否则 readOnly，detail = `capabilities.reason`。
- `labels.ts` 返回 i18n key 与 tone（success/info/warning/danger/muted），不返回中文。

- [ ] **Step 7: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/domain-source.spec.ts tests/unit/domain-library.spec.ts tests/unit/paths.spec.ts tests/unit/format.spec.ts tests/unit/labels.spec.ts tests/unit/i18n-stage1.spec.ts && pnpm typecheck && pnpm lint && pnpm format:check`
Expected: PASS。

- [ ] **Step 8: 提交**

```bash
git add frontend/package.json frontend/pnpm-lock.yaml frontend/src/i18n/zh-CN.json frontend/src/domain frontend/src/lib frontend/tests/unit
git commit -m "feat(frontend): add stage 1 domain schemas and formatting helpers

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2：API 模块与 Query keys

**Files:**
- Modify: `frontend/src/api/normalize.ts`（`parseResponse`）
- Create: `frontend/src/api/sources.ts`
- Create: `frontend/src/api/libraries.ts`
- Create: `frontend/src/api/tasks.ts`
- Create: `frontend/src/api/plans.ts`
- Create: `frontend/src/api/query-keys.ts`
- Create: `frontend/src/domain/task.ts`
- Create: `frontend/src/domain/plan.ts`
- Test: `frontend/tests/unit/api-sources.spec.ts`
- Test: `frontend/tests/unit/api-libraries.spec.ts`
- Test: `frontend/tests/unit/api-recent.spec.ts`
- Test: `frontend/tests/unit/api-query-keys.spec.ts`

**Interfaces:**
- Consumes: `api`、`request`、`AppError`、`sourceSchema`/`librarySchema`、生成的 `components` 类型。
- Produces:
  - `listSources(): Promise<Source[]>`, `getSource(id)`, `createSource(body: SourceCreate)`, `updateSource(id, body: SourceUpdate)`, `deleteSource(id)`, `testSource(id): Promise<SourceTest>`, `preflightSource(id, rootPath: string | null): Promise<Preflight>`；
  - `listLibraries(): Promise<Library[]>`, `getLibrary(id)`, `createLibrary(body: LibraryCreate)`, `updateLibrary(id, body: LibraryUpdate)`, `deleteLibrary(id)`；
  - `type TaskSummary`、`type PlanSummarySummary`（Zod 解析后的概览字段：`counts.{done,total,failed,skipped}`、`summary.{items,rename,archive}` 均为可选）；
  - `listTasks(params: { library_id?: number; page_size?: number }): Promise<PagedData<TaskSummary>>`；
  - `listPlanSummaries(params: { library_id?: number; page_size?: number }): Promise<PagedData<PlanSummarySummary>>`；
  - `queryKeys` 对象（见下）。

- [ ] **Step 1: 写失败的 API 测试**

关键用例（`tests/unit/api-sources.spec.ts`）：

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { createSource, listSources, preflightSource } from "@/api/sources";
import { AppError } from "@/api/normalize";
import { setCsrfToken } from "@/api/client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

afterEach(() => setCsrfToken(""));

it("lists and parses sources", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: [validSource] })));
  await expect(listSources()).resolves.toHaveLength(1);
});

it("posts the create payload and parses the source", async () => {
  const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: validSource }));
  vi.stubGlobal("fetch", fetchMock);
  await createSource({ name: "本地", type: "local", base_path: "/srv/media" });
  const request = fetchMock.mock.calls[0]![0] as Request;
  expect(new URL(request.url).pathname).toBe("/api/v1/sources");
  expect(request.method).toBe("POST");
});

it("sends the preflight path", async () => {
  const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { writable: true, message: "目录可写", capabilities: validCapabilities } }));
  vi.stubGlobal("fetch", fetchMock);
  await preflightSource(1, "/media/tv");
  const body = await (fetchMock.mock.calls[0]![0] as Request).clone().json();
  expect(body).toEqual({ root_path: "/media/tv" });
});

it("turns an unparseable source into a 50001 AppError", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { id: 1 } })));
  await expect(listSources()).rejects.toMatchObject({ code: 50001 });
});
```

`api-libraries.spec.ts` 覆盖 list/create/update/delete 与 40902 透传；`api-recent.spec.ts` 覆盖 `listTasks`/`listPlanSummaries` 的 query 参数（`library_id`、`page_size`）、分页解包，以及 `counts`/`summary` 缺失时仍能解析（默认空对象）；`api-query-keys.spec.ts` 断言：

```ts
expect(queryKeys.sources).toEqual(["sources"]);
expect(queryKeys.libraries).toEqual(["libraries"]);
expect(queryKeys.library(2)).toEqual(["library", 2]);
expect(queryKeys.recentTasks(3)).toEqual(["tasks", { library_id: 3, page_size: 5 }]);
expect(queryKeys.recentPlans(3)).toEqual(["plans", { library_id: 3, page_size: 3 }]);
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/unit/api-sources.spec.ts tests/unit/api-libraries.spec.ts tests/unit/api-recent.spec.ts tests/unit/api-query-keys.spec.ts`
Expected: FAIL，缺少 API 模块。

- [ ] **Step 3: 实现 `parseResponse` 与 API 模块**

`src/api/normalize.ts` 新增：

```ts
import type { ZodType } from "zod";

export function parseResponse<T>(schema: ZodType<T>, data: unknown): T {
  const result = schema.safeParse(data);
  if (!result.success) {
    throw new AppError(50001, "服务器返回了无法识别的数据", 200, result.error.issues);
  }
  return result.data;
}
```

- `sources.ts`/`libraries.ts` 用 `parseResponse(sourceSchema, await request<unknown>(...))`。
- `domain/task.ts`、`domain/plan.ts`：后端 OpenAPI 目前把 `TaskCounts`、`TaskParams`、`TaskResult`、`PlanSummary` 生成为空对象（`OmitNoneModel` 的 serializer 导致），必须用 Zod 定义运行时形状：
  ```ts
  export const taskCountsSchema = z.looseObject({
    done: z.number().int().optional(),
    total: z.number().int().optional(),
    failed: z.number().int().optional(),
    skipped: z.number().int().optional(),
  });
  export const taskSummarySchema = z.looseObject({
    id: z.number().int(),
    type: z.enum(["scan", "match", "scrape", "plan", "execute", "undo", "cleanup"]),
    status: z.enum(["pending", "running", "succeeded", "partial", "failed", "canceled", "interrupted"]),
    progress: z.number(),
    counts: taskCountsSchema.default({}),
    error_message: z.string().nullable().optional(),
    created_at_ms: z.number().int(),
  });
  export const planSummarySchema = z.looseObject({
    id: z.number().int(),
    mode: z.enum(["rename_in_place", "archive"]),
    status: z.enum(["draft", "confirmed", "executing", "completed", "partial", "failed", "canceled", "undoing", "undone", "partially_undone"]),
    summary: z
      .looseObject({
        items: z.number().int().optional(),
        rename: z.number().int().optional(),
        archive: z.number().int().optional(),
      })
      .default({}),
    created_at_ms: z.number().int(),
  });
  ```
- `tasks.ts`：调用 `/api/v1/tasks`，用 `z.object({ items: z.array(taskSummarySchema), total: z.number(), page: z.number(), page_size: z.number() })` 解析。
- `plans.ts`：调用 `/api/v1/plans`，用同样的分页 schema + `planSummarySchema` 解析。
- `query-keys.ts` 如测试所示；`recentTasks`/`recentPlans` 的 filters 排序固定，避免缓存键不稳定。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/unit/api-sources.spec.ts tests/unit/api-libraries.spec.ts tests/unit/api-recent.spec.ts tests/unit/api-query-keys.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/api frontend/tests/unit/api-*.spec.ts
git commit -m "feat(frontend): add stage 1 api modules and query keys

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3：基础交互组件（Drawer / ConfirmDialog / SegmentedControl / Toast / 空错状态）

**Files:**
- Create: `frontend/src/components/base/Drawer.vue`
- Create: `frontend/src/components/base/ConfirmDialog.vue`
- Create: `frontend/src/components/base/SegmentedControl.vue`
- Create: `frontend/src/components/base/EmptyState.vue`
- Create: `frontend/src/components/base/ErrorState.vue`
- Create: `frontend/src/components/base/ToastHost.vue`
- Create: `frontend/src/stores/toast.ts`
- Modify: `frontend/src/components/shell/AppShell.vue`（挂载 `ToastHost`）
- Test: `frontend/tests/component/drawer.spec.ts`
- Test: `frontend/tests/component/confirm-dialog.spec.ts`
- Test: `frontend/tests/component/segmented-control.spec.ts`
- Test: `frontend/tests/component/toast.spec.ts`
- Test: `frontend/tests/component/empty-error-state.spec.ts`

**Interfaces:**
- Produces:
  - `Drawer` props `{ open: boolean; title: string; description: string }`；emits `update:open`, `close`；slots default/footer；
  - `ConfirmDialog` props `{ open: boolean; title: string; description: string; confirmLabel: string; cancelLabel: string; danger?: boolean; requireText?: string; confirmDisabled?: boolean }`（`requireText` 是用户必须原样输入的确认文本；`confirmDisabled` 用于禁用被引用的删除）；emits `update:open`, `confirm`, `cancel`；
  - `SegmentedControl` props `{ modelValue: string; options: { value: string; label: string }[]; name: string; label?: string; disabled?: boolean }`；emits `update:modelValue`；
  - `EmptyState` props `{ title: string; description?: string }`，default action slot；
  - `ErrorState` props `{ code?: number; title: string; message: string; retryable?: boolean }`，emits `retry`；
  - `useToastStore()` 返回 `{ toasts, push(tone, message, duration?), dismiss(id) }`；
  - `ToastHost.vue` 无 props。

- [ ] **Step 1: 写失败测试**

`drawer.spec.ts`：挂载 `Drawer`（`open:true, title:"编辑媒体源端点", description:"..."`，slot 文本），attachTo body；断言 `document.querySelector('[role="dialog"]')` 存在、标题文本、关闭按钮点击后 `update:open` 收到 `false`、`fireEvent.keyDown(document, { key: "Escape" })` 后收到 `false`。
`confirm-dialog.spec.ts`：`requireText` 未输入或不匹配时确认按钮 disabled；输入完全匹配后 enabled；`confirmDisabled` 时即使匹配也 disabled；点击取消/确认的 emit；危险按钮的 `data-tone="danger"`。
`segmented-control.spec.ts`：渲染 3 个 radio、当前值 checked、点击另一项 emit `update:modelValue`、`disabled` 时不可点。
`toast.spec.ts`：`push("success","已保存")` 后 `toasts` 长度 1；用 fake timers 推进 4000ms 后自动移除；`ToastHost` 渲染 `role="status"`，错误 tone 渲染 `role="alert"`。
`empty-error-state.spec.ts`：空状态显示标题/描述/动作 slot；错误状态显示业务码、消息并 emit retry。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/drawer.spec.ts tests/component/confirm-dialog.spec.ts tests/component/segmented-control.spec.ts tests/component/toast.spec.ts tests/component/empty-error-state.spec.ts`
Expected: FAIL，组件不存在。

- [ ] **Step 3: 实现基础组件**

要求：
- `Drawer`：Reka UI `DialogRoot/DialogPortal/DialogOverlay/DialogContent/DialogTitle/DialogDescription/DialogClose`；自定义右侧 480px 布局、遮罩、`aria-modal`；`DialogContent` 的 `@escape-key-down` 或受控 `update:open` 处理 Esc；关闭按钮有 `aria-label`（用 `t("common.close")`）。不引入大圆角/阴影；边框用 `--line-strong`。
- `ConfirmDialog`：Reka UI `AlertDialogRoot/AlertDialogContent/...`；取消按钮放在确认之前（默认焦点不在危险按钮）；`requireText` 时渲染输入框，确认按钮在输入等于 `requireText` 前 disabled；`confirmDisabled` 直接禁用确认；确认按钮 `data-tone="danger"`。
- `SegmentedControl`：`<fieldset>` + 原生 radio；视觉为分段控件；键盘与屏幕阅读器由 radio group 提供。
- `EmptyState`/`ErrorState`：语义化；错误码小号等宽；动作 slot/emit。
- `toast.ts`：Pinia setup store；`push` 生成递增 id、设置 `setTimeout` 自动 dismiss；`dismiss` 清 timer；测试可 `vi.useFakeTimers`。
- `ToastHost.vue`：`aria-live="polite"` 容器；每条 `role` 按 tone；固定在右下角，`z-index` 高于抽屉；只读文案来自传入的 message。
- `AppShell` 在 `main` 后挂 `<ToastHost />`。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/drawer.spec.ts tests/component/confirm-dialog.spec.ts tests/component/segmented-control.spec.ts tests/component/toast.spec.ts tests/component/empty-error-state.spec.ts && pnpm typecheck && pnpm lint && pnpm format:check`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/base frontend/src/stores/toast.ts frontend/src/components/shell/AppShell.vue frontend/tests/component
git commit -m "feat(frontend): add drawer dialog toast and segmented controls

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4：领域展示组件（PathText / 状态徽标 / 能力 chips / 源状态）

**Files:**
- Create: `frontend/src/components/base/PathText.vue`
- Create: `frontend/src/components/base/StatusBadge.vue`
- Create: `frontend/src/components/base/ReadOnlyBadge.vue`
- Create: `frontend/src/components/base/CapabilityChips.vue`
- Create: `frontend/src/components/base/SourceStatus.vue`
- Create: `frontend/src/components/base/RelativeTime.vue`
- Test: `frontend/tests/component/path-text.spec.ts`
- Test: `frontend/tests/component/status-components.spec.ts`

**Interfaces:**
- Produces:
  - `PathText` props `{ path: string; max?: number }`；
  - `StatusBadge` props `{ tone: "success" | "info" | "warning" | "danger" | "muted"; label: string; title?: string }`；
  - `ReadOnlyBadge` props `{ writable: boolean; reason?: string | null }`；
  - `CapabilityChips` props `{ capabilities: Capabilities }`；
  - `SourceStatus` props `{ source: Source }`；
  - `RelativeTime` props `{ ms: number | null }`，用 `relativeTime` + `t` + `formatDateTime` 渲染。

- [ ] **Step 1: 写失败测试**

`path-text.spec.ts`：挂载 `PathText`（长路径）；显示中间截断（含 `…`、保留扩展名）；`title` 是完整路径；点击复制调用 `navigator.clipboard.writeText` 并显示“已复制”，1.5s 后恢复（fake timers）。
`status-components.spec.ts`：
- `StatusBadge` 渲染文字与 `data-tone`；颜色不是唯一信号（有文本）。
- `ReadOnlyBadge`：`writable=true` -> “可写” success；`false` + reason -> “只读” warning 且 `title` 含 reason。
- `CapabilityChips`：三项“列出/写/上传”，不可用项有删除线与 `aria-disabled`，driver 文本显示。
- `SourceStatus`：四个状态（可写 / 只读 / 未检测 / 连接失败）分别渲染，错误 detail 可见。
- `RelativeTime`：`null` -> “从未”；5 分钟 -> “5 分钟前”；更早 -> 本地日期；用 i18n。 

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/path-text.spec.ts tests/component/status-components.spec.ts`
Expected: FAIL，组件不存在。

- [ ] **Step 3: 实现展示组件**

要求：
- `PathText` 用 `middleTruncate`；等宽 `--font-mono`；单行；复制按钮 1.5s 状态；`aria-label` 含完整路径；不使用 `word-break: break-all`。
- `StatusBadge` 用 6px 圆点 + 文本；tone 映射 `success/info/warning/danger/muted` 到 token；不可只用颜色。
- `ReadOnlyBadge` 复用 `StatusBadge`；原因放 `title` 与可访问描述。
- `CapabilityChips` 用 `--text-muted`/删除线表示不可用；driver 用等宽小字。
- `SourceStatus` 调 `sourceStatus`；detail 用文本显示；只读且无 `capabilities.reason` 时回退到 `t("source.status.noPreflight")`（“未通过写入预检”）。
- `RelativeTime`：`relativeTime(ms)` 返回 key/count；模板 `t(result.key, result)`；`relative.date` 用 `formatDateTime(result.ms)`。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/path-text.spec.ts tests/component/status-components.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/base frontend/tests/component/path-text.spec.ts frontend/tests/component/status-components.spec.ts
git commit -m "feat(frontend): add path and status display components

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5：媒体源端点表单 Drawer

**Files:**
- Modify: `frontend/src/components/base/AppInput.vue`（新增可选 `mono?: boolean`，路径字段使用等宽）
- Create: `frontend/src/components/sources/SourceFormDrawer.vue`
- Test: `frontend/tests/component/source-form-drawer.spec.ts`

**Interfaces:**
- Consumes: `Drawer`、`AppButton`、`AppInput`、`Field`、`SegmentedControl`、`Banner`、`createSourceFormSchema`、`toSourcePayload`、`createSource`/`updateSource`、`setCsrfToken`（间接）。
- Produces: `SourceFormDrawer` props `{ open: boolean; source?: Source }`；emits `update:open`, `saved(source: Source)`。

- [ ] **Step 1: 写失败测试**

关键用例：

```ts
it("creates a local source", async () => {
  const wrapper = await mountDrawer({ open: true });
  await setField(wrapper, "source-name", "本地 NAS");
  await setField(wrapper, "source-base-path", "/srv/media");
  await submit(wrapper);
  expect(createSource).toHaveBeenCalledWith({
    name: "本地 NAS", type: "local", base_path: "/srv/media",
  });
  expect(wrapper.emitted("saved")).toHaveLength(1);
});

it("requires base_path and shows the error under the field", async () => {
  const wrapper = await mountDrawer({ open: true });
  await submit(wrapper);
  expect(wrapper.text()).toContain("请输入路径。");
  expect(createSource).not.toHaveBeenCalled();
});

it("creates a token-mode OpenList source", async () => {
  const wrapper = await mountDrawer({ open: true });
  await chooseSegmented(wrapper, "source-type", "openlist");
  await setField(wrapper, "source-name", "OpenList 主");
  await setField(wrapper, "source-base-url", "http://127.0.0.1:5244");
  await setField(wrapper, "source-token", "secret");
  await submit(wrapper);
  expect(createSource).toHaveBeenCalledWith(expect.objectContaining({ type: "openlist", auth_mode: "token", token: "secret" }));
});

it("keeps existing secrets when editing with empty fields", async () => {
  const wrapper = await mountDrawer({ open: true, source: openlistSource });
  expect(wrapper.get('[data-testid="source-type"] input[type="radio"]').attributes("disabled")).toBeDefined();
  await setField(wrapper, "source-name", "改名");
  await submit(wrapper);
  const payload = vi.mocked(updateSource).mock.calls[0]?.[1];
  expect(payload).not.toHaveProperty("token");
  expect(payload).not.toHaveProperty("password");
});

it("requires a new secret when the auth mode changes", async () => {
  const wrapper = await mountDrawer({ open: true, source: openlistSource });
  await chooseSegmented(wrapper, "source-auth-mode", "password");
  await setField(wrapper, "source-username", "admin");
  await submit(wrapper);
  expect(wrapper.text()).toContain("请输入密码。");
  expect(updateSource).not.toHaveBeenCalled();
});

it("maps a 40001 path error to base_path", async () => {
  vi.mocked(createSource).mockRejectedValueOnce(new AppError(40001, "本地基础目录不存在或不是目录", 400));
  const wrapper = await mountDrawer({ open: true });
  await setField(wrapper, "source-name", "本地");
  await setField(wrapper, "source-base-path", "/missing");
  await submit(wrapper);
  expect(wrapper.text()).toContain("本地基础目录不存在或不是目录");
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/source-form-drawer.spec.ts`
Expected: FAIL，组件不存在。

- [ ] **Step 3: 实现 `SourceFormDrawer.vue`**

要求：
- Drawer 标题/描述按 create/edit 区分；编辑时类型 radio 禁用，名称/路径可改。
- `AppInput` 增加 `mono?: boolean`，为 true 时给 input 加 `mono` class（`font-family: var(--font-mono)`）；路径字段（基础目录、根路径）使用。
- 类型切换时清空对方字段；local 显示名称 + 基础目录；openlist 显示名称 + Base URL + 认证方式（默认 `token`）+ Token 或用户名/密码。
- 编辑已有 OpenList secret：字段为空；显示“已配置”徽标和“留空表示不修改”。
- 表单用 `createSourceFormSchema({ editing })`；错误映射到字段，`Field` 显示；表单级错误用 `role="alert"`。
- 提交 `createSource`/`updateSource`；成功 emit `saved`；保存中按钮 loading；失败 40001 用已知消息映射：
  - `"本地基础目录不存在或不是目录"` -> `base_path`
  - `"新的基础目录不再包含已有媒体库"` -> `base_path`
  - `"OpenList base_url 必须是 http(s) 地址"` -> `base_url`
  - `"token 模式必须提供 token"` -> `token`
  - `"password 模式必须提供 username 与 password"` -> `username`/`password`
  - 其他 -> 表单级 `translateError`。
- 编辑时切换认证方式（token <-> password）必须填写新凭据；表单 schema 接收 `source.auth_mode` 作为 `originalAuthMode`。
- 不在表单内自动测试；由页面在 `saved` 后调用 test。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/source-form-drawer.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/base/AppInput.vue frontend/src/components/sources/SourceFormDrawer.vue frontend/tests/component/source-form-drawer.spec.ts
git commit -m "feat(frontend): add source create and edit form

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6：写入预检 Dialog

**Files:**
- Create: `frontend/src/components/sources/PreflightDialog.vue`
- Test: `frontend/tests/component/preflight-dialog.spec.ts`

**Interfaces:**
- Consumes: `Drawer`、`AppInput`、`Field`、`AppButton`、`StatusBadge`、`CapabilityChips`、`preflightSource`、`translateError`。
- Produces: `PreflightDialog` props `{ open: boolean; source: Source; libraryRoots: string[] }`；emits `update:open`, `preflighted(result: Preflight)`。

- [ ] **Step 1: 写失败测试**

用例：
- local source 默认路径为 `source.base_path`；openlist 默认 `/`。
- 输入路径并提交调用 `preflightSource(source.id, path)`。
- 成功显示 `writable`/`message`、能力 chips、driver 与 `checked_at_ms`（用 `formatDateTime`）；emit `preflighted`。
- 失败（AppError 40001）在路径字段显示后端消息；不 emit。
- 预检路径 datalist 包含 `libraryRoots`。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/preflight-dialog.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现 `PreflightDialog.vue`**

要求：
- 标题 `t("source.preflightTitle")`；说明 `preflightHint`；路径字段等宽（`AppInput mono`）；datalist 来自 `libraryRoots`。
- 提交中禁用；结果区域显示可写/只读、message、`CapabilityChips`；只读用 warning。
- 成功后 emit `preflighted`，父页面负责 invalidate sources/libraries 与 toast。
- 失败用 `translateError`；路径字段错误若后端消息是“预检路径...”则落在路径字段。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/preflight-dialog.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/sources/PreflightDialog.vue frontend/tests/component/preflight-dialog.spec.ts
git commit -m "feat(frontend): add source write preflight dialog

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7：媒体源端点列表页

**Files:**
- Create: `frontend/src/pages/SourcesPage.vue`
- Test: `frontend/tests/component/sources-page.spec.ts`

**Interfaces:**
- Consumes: `useQuery` + `queryKeys.sources/libraries`、`listSources`/`listLibraries`/`testSource`/`deleteSource`、`SourceFormDrawer`、`PreflightDialog`、`ConfirmDialog`、`SourceStatus`、`CapabilityChips`、`PathText`、`RelativeTime`、`EmptyState`/`ErrorState`、`useToastStore`、`translateError`。
- Produces: 页面组件；无新增公共接口。

- [ ] **Step 1: 写失败测试**

用例（mock API 模块；QueryClient `retry:false`）：
- 渲染源列表；每行显示名称、类型、`PathText`、能力 chips、`SourceStatus`、最后检测时间。
- 无源时显示空状态与“添加媒体源端点”按钮。
- 点击“添加”打开 `SourceFormDrawer`；保存后 invalidate sources 并调用 `testSource`，toast 成功。
- 编辑按钮把 source 传入 drawer。
- 点击“测试连接”调用 `testSource`，结果 message 出现在 toast/行内，sources query 失效。
- 点击“刷新全部状态”对每个源串行调用 `testSource`；全部完成后 invalidate sources；失败计数进入 toast，不阻断其他源。
- 预检按钮打开 `PreflightDialog`，传 `libraryRoots`（从 libraries 过滤该 endpoint）。
- 删除：有引用库时弹窗列出库名并禁用确认；无引用时确认调用 `deleteSource`、invalidate、toast。
- 后端 40901 删除失败显示可读错误，不关闭弹窗。
- 查询失败显示 `ErrorState` 与重试。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/sources-page.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现 `SourcesPage.vue`**

要求：
- 页头：标题/说明、`添加媒体源端点`（primary）、`刷新全部状态`（secondary）。刷新按钮对每个源串行调用 `testSource`，记录失败数；完成后 invalidate sources+libraries；全部成功 toast `source.refreshed`，有失败 toast `source.refreshPartial`；按钮在刷新中 disabled。
- 表格列：名称/类型/地址或基础目录/能力/状态/最后检测/操作。行操作：测试连接、写入预检、编辑、删除。只读/未检测/失败状态用 `SourceStatus`。
- 表格外层 `.table-wrap { overflow-x: auto; }`，页面 body 不横向溢出；移动端表格卡片化与 44px 触控目标留到阶段 5，本阶段至少可操作。
- 删除弹窗：引用库列表（名称 + 根路径），有引用时通过 `confirmDisabled` 禁用确认；无引用时确认删除；错误保留弹窗。
- 保存后：toast `source.created/updated`；`queryClient.invalidateQueries({queryKey: queryKeys.sources})` 与 libraries；随后 `await testSource(saved.id)`，成功 toast 连接结果，失败 toast 错误；sources invalidate。
- 预检成功后 invalidate sources + libraries（后端会同步 writable）。
- 无死按钮；测试/预检失败显示具体消息。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/sources-page.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/pages/SourcesPage.vue frontend/tests/component/sources-page.spec.ts
git commit -m "feat(frontend): add sources list page

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 8：媒体库列表页

**Files:**
- Create: `frontend/src/pages/LibrariesPage.vue`
- Test: `frontend/tests/component/libraries-page.spec.ts`

**Interfaces:**
- Consumes: `useQuery` + `queryKeys.libraries/sources`、`listLibraries`/`listSources`/`deleteLibrary`、`ReadOnlyBadge`、`PathText`、`RelativeTime`、`ConfirmDialog`、`EmptyState`/`ErrorState`、`useToastStore`、`formatCount`。
- Produces: 页面组件。

- [ ] **Step 1: 写失败测试**

用例：
- 渲染库列表：名称、媒体类型标签、源端点名称（由 sources 解析）、根路径、只读徽标与原因、上次扫描（相对时间/从未）、统计剧集数。
- 空状态 + “创建媒体库”链接到 `/libraries/new`。
- 行点击/“查看”进入 `/libraries/:id`。
- 删除：`stats.series > 0` 时要求输入库名；输入匹配后启用；成功调用 `deleteLibrary`、invalidate、toast；失败保留弹窗。
- sources 查询失败但 libraries 成功时，源端点列显示 `—`，不阻断页面。
- 查询失败显示 `ErrorState`。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/libraries-page.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现 `LibrariesPage.vue`**

要求：
- 表格列：名称/类型/源端点/根路径/状态/上次扫描/操作。
- `ReadOnlyBadge` 用 `effective_writable` 与 `read_only_reason`。
- 表格外层 `.table-wrap { overflow-x: auto; }`，页面 body 不横向溢出。
- 创建按钮路由到 `/libraries/new`；行“查看”路由到详情。
- 删除弹窗按 `stats.series > 0` 决定 `requireText`（库名）。
- 不显示编辑按钮（编辑在详情页）；不显示扫描/匹配/计划。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/libraries-page.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/pages/LibrariesPage.vue frontend/tests/component/libraries-page.spec.ts
git commit -m "feat(frontend): add libraries list page

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 9：媒体库三步创建向导

**Files:**
- Create: `frontend/src/pages/LibraryWizardPage.vue`
- Test: `frontend/tests/component/library-wizard-page.spec.ts`

**Interfaces:**
- Consumes: `useQuery` + `queryKeys.sources/libraries`、`createLibrary`、`libraryFormSchema`、`defaultProviderFor`/`defaultFallbackFor`/`fallbackFromChoice`/`choiceFromFallback`、`toLibraryCreate`、`findRootConflicts`、`SegmentedControl`、`Field`/`AppInput`/`AppButton`/`Banner`、`translateError`、`useToastStore`。
- Produces: 页面组件；路由 `/libraries/new`（Task 11 注册）。

- [ ] **Step 1: 写失败测试**

用例：
- 无源端点：显示阻塞状态与“去添加媒体源端点”链接，向导不可提交。
- 第 1 步：名称/媒体类型必填；切换到 anime 后默认 provider 显示 Bangumi、回退链显示 Bangumi → TMDB；tv/movie 显示 TMDB、无回退。
- 第 2 步：必选源端点；根路径非 `/` 开头显示字段错误；当根路径与已有库重叠时显示 `rootConflictTitle` 与冲突库名，创建按钮禁用。
- 第 3 步：语言默认 `zh-CN`；自动执行默认关且显示预留说明；提交调用 `createLibrary`，payload 含 provider/fallback/language/auto_execute；成功 toast + 跳转 `/libraries/:id`。
- 后端 40902（本地缓存未发现）：显示冲突列表/错误，不跳转。
- “上一步/下一步”保留已填值。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/library-wizard-page.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现 `LibraryWizardPage.vue`**

要求：
- 三步单页；步骤指示用文本 + 序号（真实顺序）；表单状态保留。
- 第 1 步：`source`/`library` 字段；媒体类型 `SegmentedControl`；切换时若 provider/fallback 仍是上一个媒体类型的默认值，则更新为新默认；用户手动改过则不覆盖（用 `providerTouched`/`fallbackTouched` 标记）。
- 第 2 步：源端点用原生 `select`（label “媒体源端点”）；根路径等宽，默认 local `base_path` / openlist `/`；`findRootConflicts` 实时提示；冲突时禁用“创建”。后端 40902 时从缓存 libraries 过滤同 endpoint 的重叠项并展示。
- 第 3 步：provider 原生 select（TMDB/Bangumi）；fallback 原生 select（无/TMDB/Bangumi/Bangumi → TMDB）；language 输入；auto_execute checkbox + 说明；`useDefaultsNote` 常驻。
- 创建成功：`queryClient.invalidateQueries(queryKeys.libraries)`；`router.push({name:"libraryDetail", params:{id}})`；toast `library.created`。
- 不显示扫描按钮；不显示排除/模板编辑器。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/library-wizard-page.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/pages/LibraryWizardPage.vue frontend/tests/component/library-wizard-page.spec.ts
git commit -m "feat(frontend): add library creation wizard

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 10：媒体库详情概览与元数据编辑

**Files:**
- Create: `frontend/src/pages/LibraryDetailPage.vue`
- Create: `frontend/src/components/libraries/LibrarySettingsDrawer.vue`
- Test: `frontend/tests/component/library-detail-page.spec.ts`
- Test: `frontend/tests/component/library-settings-drawer.spec.ts`

**Interfaces:**
- Consumes: `useQuery` `queryKeys.library(id)`、`libraries`、`sources`、`recentTasks(id)`、`recentPlans(id)`；`getLibrary`/`updateLibrary`/`deleteLibrary`/`listSources`/`listTasks`/`listPlanSummaries`；`ReadOnlyBadge`、`PathText`、`StatusBadge`、`RelativeTime`、`ConfirmDialog`、`LibrarySettingsDrawer`、`formatCount`、`taskStatusLabelKey`/`planStatusLabelKey`/`toneFor*`、`TaskSummary`/`PlanSummarySummary`。
- Produces: `LibrarySettingsDrawer` props `{ open: boolean; library: Library }`；emits `update:open`, `saved(library: Library)`。

- [ ] **Step 1: 写失败测试**

详情页用例：
- 渲染页头：名称、源端点名、根路径、provider/language、上次扫描、只读徽标（`effective_writable=false` + reason）。
- 统计五项数值；加载时骨架/占位，不显示 0 造成误解（测试查询 pending 时显示骨架）。
- 只读横幅在 `effective_writable=false` 时常驻；可写时不显示。
- 最近任务 5 条：类型/状态/进度百分比；`counts.done/total` 存在时显示计数；空时 `library.noTasks`。
- 最近计划 3 条：ID/模式/状态；`summary.items` 存在时显示条目数；空时 `library.noPlans`。
- 编辑按钮打开 `LibrarySettingsDrawer`；保存后 invalidate `library`/`libraries`，toast。
- 删除：`stats.series > 0` 要求输入库名；成功 `router.push("/libraries")` + invalidate + toast。
- 404 显示 `ErrorState`；查询失败可重试。

`LibrarySettingsDrawer` 用例：
- 预填 name/provider/fallback/language/auto_execute。
- 修改后保存调用 `updateLibrary(id, partial)`，只发变更字段（至少包含 name 等）；成功 emit `saved`。
- 名称空显示错误；不发送 root/endpoint/media_type（本阶段不编辑这些）。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/library-detail-page.spec.ts tests/component/library-settings-drawer.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现详情页与设置 Drawer**

要求：
- 页头：标题、`ReadOnlyBadge`、元信息行（源端点、`PathText` 根路径、provider、language、上次扫描）；操作只有“编辑”“删除”。
- 概览：统计条（5 项，数字 tabular-nums）；只读 Banner（reason + 允许的操作说明）；最近任务表（最多 5，按 `created_at_ms` 显示相对时间；`counts.done/total` 有则显示）；最近计划表（最多 3，`summary.items`）。
- 最近任务/计划的查询失败不阻断主详情：各自显示小错误/空状态。
- `LibrarySettingsDrawer`：原生 select/checkbox；保存只提交变更键；错误字段级/表单级。
- 删除确认：库名输入条件；成功后 invalidate `libraries` + `library(id)`，导航到列表。
- 不显示扫描/匹配/计划动作；不显示未实现的标签页（只展示“概览”内容，不加空 Tabs）。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/library-detail-page.spec.ts tests/component/library-settings-drawer.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/pages/LibraryDetailPage.vue frontend/src/components/libraries frontend/tests/component/library-detail-page.spec.ts frontend/tests/component/library-settings-drawer.spec.ts
git commit -m "feat(frontend): add library detail and settings

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 11：路由与导航接线

**Files:**
- Modify: `frontend/src/navigation.ts`
- Modify: `frontend/src/router/index.ts`
- Modify: `frontend/src/components/shell/SidebarNav.vue`
- Modify: `frontend/tests/component/app-shell.spec.ts`
- Modify: `frontend/tests/unit/router-guards.spec.ts`
- Test: `frontend/tests/component/navigation.spec.ts`（或扩展 app-shell）

**Interfaces:**
- Consumes: `navSections`、`AppShell`、现有 `routes`/`installGuards`。
- Produces:
  - `NavItem` 增加 `path: string` 与 `matchPrefix?: string`；
  - 资产分组：媒体库（`/libraries`，`matchPrefix: "/libraries"`）、媒体源端点（`/sources`）；
  - 路由：`/libraries`、`/libraries/new`、`/libraries/:id(\\d+)`、`/sources` 作为 AppShell 子路由，meta titleKey。

- [ ] **Step 1: 写失败测试**

- AppShell：导航包含“工作 / 仪表盘”和“资产 / 媒体库 / 媒体源端点”；在 `/libraries/:id` 时“媒体库”链接有 `aria-current="page"`（或 `is-active` + 可访问描述），在 `/sources` 时“媒体源端点”高亮；仪表盘仍高亮只在 `/`。
- 路由守卫：未登录访问 `/sources`、`/libraries`、`/libraries/new`、`/libraries/1` 都跳 `/login` 且 `returnTo` 正确；已登录可进入。
- 路由匹配：`/libraries/new` 解析为 `libraryNew`，不会被 `/libraries/:id` 吞掉；`/libraries/abc` 走 catch-all 回 `/`。
- 页面标题 meta：`/sources` -> `nav.sources`；`/libraries` -> `nav.libraries`；`/libraries/new` -> `library.createTitle`；`/libraries/:id` -> `library.detailTitle`。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm vitest run tests/component/app-shell.spec.ts tests/unit/router-guards.spec.ts`
Expected: FAIL（缺少导航项/路由）。

- [ ] **Step 3: 修改 `navigation.ts` 与 `router/index.ts`**

- `NavItem` 增加 `path`、`matchPrefix`；`navSections` 在 `nav.work` 后追加 `{ key:"nav.assets", items: [ {name:"libraries", path:"/libraries", matchPrefix:"/libraries", labelKey:"nav.libraries", icon: LibraryBig }, {name:"sources", path:"/sources", labelKey:"nav.sources", icon: Server} ] }`（图标用 `@lucide/vue`）。
- `SidebarNav` 的 active 判定：`route.path === item.matchPrefix || route.path.startsWith(item.matchPrefix + "/")`（无 matchPrefix 用 path 精确）。改用 `<RouterLink custom v-slot="{ href, navigate }">` 渲染 `<a>`，自行设置 `aria-current="page"` 与 `is-active` class（不要依赖 RouterLink 的 exact active 处理嵌套）；CSS 的 `.router-link-exact-active` 改为 `.sidebar__link.is-active`。
- 路由：在 AppShell 的 `children` 中追加 sources/libraries 路由；`/libraries/new` 在 `/libraries/:id(\\d+)` 之前；meta `titleKey`。守卫无需改动（父路由无 public）。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm vitest run tests/component/app-shell.spec.ts tests/unit/router-guards.spec.ts && pnpm typecheck && pnpm lint`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/navigation.ts frontend/src/router/index.ts frontend/src/components/shell/SidebarNav.vue frontend/tests/component/app-shell.spec.ts frontend/tests/unit/router-guards.spec.ts
git commit -m "feat(frontend): wire asset routes and navigation

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 12：Playwright E2E 与阶段门禁

**Files:**
- Modify: `frontend/package.json`（`@playwright/test` 1.65.1、`e2e` 脚本）
- Modify: `frontend/vite.config.ts`（Vitest 排除 `tests/e2e/**`）
- Modify: `frontend/eslint.config.js`（`tests/e2e/**/*.mjs` 的 Node globals）
- Modify: `frontend/tsconfig.json`（include `playwright.config.ts`）
- Modify: `.gitignore`（`frontend/tests/e2e/.tmp/`）
- Modify: `frontend/README.md`
- Create: `frontend/playwright.config.ts`
- Create: `frontend/tests/e2e/prepare.mjs`
- Create: `frontend/tests/e2e/mock-openlist.mjs`
- Test: `frontend/tests/e2e/assets.spec.ts`

**Interfaces:**
- Consumes: 全部阶段 1 页面与 API。
- Produces: `pnpm e2e`；E2E 临时目录 `frontend/tests/e2e/.tmp/{data,media}`；mock OpenList 端口 5244（可写）与 5245（只读）。

- [ ] **Step 1: 安装 Playwright 并写失败 E2E**

在 `package.json` 的 devDependencies 增加 `"@playwright/test": "1.65.1"`，scripts 增加 `"e2e": "playwright test"`。Run: `cd frontend && pnpm install && pnpm exec playwright install chromium`。

`playwright.config.ts`：

```ts
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  workers: 1,
  use: { baseURL: "http://127.0.0.1:5173", trace: "retain-on-failure" },
  webServer: [
    {
      command: "node tests/e2e/mock-openlist.mjs",
      url: "http://127.0.0.1:5244/health",
      reuseExistingServer: !process.env.CI,
    },
    {
      command:
        "node tests/e2e/prepare.mjs && cd ../backend && MS_DATA_DIR=../frontend/tests/e2e/.tmp/data uv run uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8080",
      url: "http://127.0.0.1:8080/healthz",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "pnpm dev --host 127.0.0.1 --port 5173",
      url: "http://127.0.0.1:5173",
      reuseExistingServer: !process.env.CI,
    },
  ],
});
```

`prepare.mjs`：删除并重建 `tests/e2e/.tmp/data` 与 `tests/e2e/.tmp/media`；media 目录中写入一个小的 `Show.S01E01.mkv`（内容任意）以满足阶段 2 的后续扩展。

`mock-openlist.mjs`：用 Node `http` 启动 5244（可写）与 5245（只读）两个服务器，提供：
- `GET /health` -> 200 `{ok:true}`
- `POST /api/auth/login` -> `{code:200,data:{token:"mock-token"}}`
- `POST /api/fs/list` -> `{code:200,data:{content:[],total:0}}`
- `POST /api/fs/get` -> 对 `/`、`/anime` 与已存在路径返回 `{code:200,data:{name,is_dir:true,size:0,modified:null}}`；不存在返回 404
- `POST /api/fs/mkdir`、`PUT /api/fs/put`、`POST /api/fs/rename`、`POST /api/fs/remove` -> 可写服务器维护内存目录树并返回 `{code:200,data:{}}`；只读服务器返回 403 `{code:403,message:"read-only"}`
- 接受任意 `Authorization` 头；忽略上传内容大小。

`assets.spec.ts` 用一个 `test("asset flow")` 串联以下步骤（每步用注释标明；失败时 Playwright 的调用日志能定位步骤）：
1. `/` -> `/setup`，管理员 `admin` / `password123`。
2. `/sources`：创建本地源（base path = `path.resolve("tests/e2e/.tmp/media")`）；保存后自动测试；点“写入预检”，默认路径，结果“可写”；行状态“可写”。
3. 创建 OpenList 可写源（`http://127.0.0.1:5244`，token `mock-token`）；测试 + 预检 -> 可写。
4. 创建 OpenList 只读源（`http://127.0.0.1:5245`）；预检 -> 只读，行显示原因。
5. `/libraries/new`：本地源，tv，根路径 = media 目录；三步后创建；详情显示统计 0、可写。
6. 再建一个库在只读 OpenList 源上（anime，根路径 `/anime`）；详情显示只读徽标与原因。
7. 本地源重复根路径 -> 向导显示冲突库；创建被阻止/后端 40902 可读。
8. 源列表删除被引用的本地源 -> 弹窗列出引用库，确认禁用。
9. 375×812：`/sources` 与 `/libraries` 无横向滚动，行操作可达。

- [ ] **Step 2: 运行 E2E 确认失败（实现前）**

Run: `cd frontend && pnpm e2e`
Expected: FAIL，页面/路由/表单尚未满足流程。

- [ ] **Step 3: 调整 Vitest、ESLint、README**

- `vite.config.ts` 的 `test.include` 改为 `["tests/unit/**/*.spec.ts", "tests/component/**/*.spec.ts"]`，避免 Vitest 拾取 Playwright。
- `eslint.config.js` 的 Node globals block `files` 增加 `"tests/e2e/**/*.mjs"`。
- 根 `.gitignore` 增加 `frontend/tests/e2e/.tmp/`，避免 E2E 数据与媒体进入版本库。
- README 增加阶段 1 命令：`pnpm e2e`、mock OpenList 说明、E2E 临时目录。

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
git add frontend/package.json frontend/pnpm-lock.yaml frontend/playwright.config.ts frontend/tsconfig.json frontend/tests/e2e frontend/vite.config.ts frontend/eslint.config.js frontend/README.md .gitignore
git commit -m "test(frontend): add stage 1 e2e and quality gates

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## 完成定义

阶段 1 完成时，以下全部成立：

- [ ] 源端点：列表、创建、编辑、测试连接、写入预检、删除；本地与 OpenList 字段切换正确；编辑时空秘密不覆盖；被引用端点删除前列出媒体库。
- [ ] 媒体库：列表、三步创建向导、详情概览（统计/只读/最近任务/最近计划）、元数据编辑、删除；根路径重叠可定位到具体库；anime 默认 Bangumi → TMDB。
- [ ] 只读状态在源端点、媒体库列表、详情一致使用 `effective_writable` / `read_only_reason` 或源端点能力与错误。
- [ ] 导航与路由：资产分组、嵌套路由高亮、未登录守卫、`/libraries/new` 不被 `:id` 吞掉。
- [ ] 所有文案走 i18n；不出现扫描/匹配/计划的假按钮。
- [ ] `pnpm typecheck`、`pnpm lint`、`pnpm format:check`、`pnpm test:coverage`、`pnpm build`、`pnpm check:bundle`、`pnpm check:openapi`、`pnpm e2e` 全部通过。
- [ ] E2E 覆盖本地源 + 可写/只读 OpenList 假端点、库创建、只读徽标、根路径冲突、引用删除与 375px 布局。

## 后续计划（本计划不实现）

- 阶段 2：扫描入口、任务中心、SSE 与轮询回退、全局活动条实时状态、真实仪表盘。
- 阶段 3：审核工作台、候选搜索、锁定/清除/刮削、文件列表。
- 阶段 4：计划列表/账本/确认/执行/撤销。
- 阶段 5：设置页、排除规则/模板编辑器、危险区、完整 a11y/axe 与视觉基线。
