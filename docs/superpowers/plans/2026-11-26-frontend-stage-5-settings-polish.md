# 前端阶段 5：设置、库详情标签页与收尾 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付阶段 5 的收尾能力：真实设置页、媒体库详情六标签页（含「剧集」）、命令面板、移动端底部工作栏、axe / 视觉基线 / 空错载入状态，以及全部质量门禁。

**Architecture:** 在阶段 0–4 的 Vue Router、TanStack Query、Pinia、openapi-fetch 与 Reka UI 之上继续扩展。设置页按后端 `GET/PATCH /settings` 的真实字段分节；库详情从单页分区重构为 URL 同步的标签页，剧集标签复用 `listSeries` / `SeriesDetailPanel`；模板预览在 `src/lib/template-render.ts` 本地复刻后端 `render_template`；命令面板只把已有入口变成快捷键；移动端底部栏替代 640px 以下的一行侧栏。

**Tech Stack:** 沿用阶段 0–4：Vue 3.5.46 / Vue Router 5.5.1 / Pinia 4.1.0 / @tanstack/vue-query 5.108.4 / openapi-fetch 0.17.0 / vue-i18n 11.4.23 / Zod 4.6.7 / Reka UI 2.11.0 / Lucide / Vite 8.3.8 / TypeScript 5.9.3 / Vitest 5.1.1 / Playwright 1.65.1。新增 devDependency `@axe-core/playwright@4.14.1`；不新增运行时依赖。

**Spec:** `docs/frontend-design.md` §5.6 媒体库详情、§5.11 设置、§8.4 键盘与命令面板、§9 响应式 / 可访问性 / 国际化、§10.4–10.7 测试 / 门禁 / 构建 / 性能、§11 实施顺序第 5 阶段、§12.1 后端实现状态；范围与设计决定以 2026-11-26 对话确认为准。

**执行前置：** 先提交本计划文档（`docs(frontend): add stage 5 implementation plan`），再按任务执行。

## Global Constraints

- 不改后端；不新增运行时依赖。唯一新增依赖是 devDependency `@axe-core/playwright@4.14.1`（Task 10）。
- 同源部署，`credentials: "same-origin"`；CSRF Token 只在内存，写请求由阶段 0 的客户端中间件注入。
- 复用设计 token 与基础组件；不使用大圆角、渐变、柔和投影；状态不能只靠颜色表达。
- 不伪造能力：设置页不出现 Provider 测试按钮、日志级别、扫描计划、自动执行在线开关；命令面板不出现后端不支持的动作。
- 所有用户可见文案走 `vue-i18n` key；E2E 断言使用界面中文。
- 所有列表筛选与分页同步到 URL；剧集标签的 `tab`、`state`、`q`、`page`、`page_size`、`series` 必须可刷新恢复。
- 写操作 mutation 不自动重试；提交中禁用对应按钮，避免重复写入。
- 只读媒体库仍可扫描、匹配、审核、生成 / 确认计划；配置编辑（排除规则 / 命名模板）与删除不受只读限制，删除只受“运行中任务”限制。
- 时间用 `formatDateTime` / `RelativeTime`；路径用 `PathText`；数字用 `formatCount`。
- 测试覆盖率阈值沿用阶段 0：行 / 函数 / 语句 ≥ 80%，分支 ≥ 70%。
- 入口 JS gzip < 250KB；审核与计划详情 chunk 各 < 80KB gzip。
- 每个任务提交前额外运行 `pnpm typecheck`；失败先修复，不要带着类型错误提交。
- 单元 / 组件测试命令：`pnpm exec vitest run <path>`；全量：`pnpm test`。
- E2E 数据由 `tests/e2e/prepare.mjs` 每次运行重置；`assets.spec.ts` 必须先于其他 E2E 文件创建数据；本阶段所有新 E2E 断言并入该流程。

## 范围与设计决定（2026-11-26 已确认）

- 设置页路由为 `/settings`；侧栏新增「系统」分组，用户菜单的禁用占位改为真实链接。
- 设置页按设计 §5.11 分节：账户、元数据源、代理、缓存、外观、系统、关于。秘密字段只显示“已配置 / 未配置”，支持替换与清除；空字符串表示清除并回退环境变量默认值，不发送表示保持不变。
- 健康检查用 `GET /healthz` 的 200 / 503 两种响应；设置页显示数据库状态并提供刷新。鉴权状态用公开的 `GET /auth/status`。
- 库详情标签为：概览 / 剧集 / 排除规则 / 命名模板 / 计划 / 危险区；默认概览，URL `?tab=series` 等可直达。概览保留现有统计、最近任务、最近计划。
- 剧集标签使用服务端分页列表与状态 / 关键词筛选，页大小 50 / 100 / 200；行点击打开右侧抽屉，抽屉复用 `SeriesDetailPanel`（季集 / 文件标签）。
- 计划标签使用阶段 4 的全局分页接口 `listPlanSummaries({ library_id, page_size: 100 })`，超过 100 条提示“只显示最近 100 条”，不再使用无分页接口。
- 排除规则编辑器把空列表解释为后端默认值；默认扩展名 9 种、目录 4 种、关键字 3 个、50 MB。
- 命名模板预览在本地实现，必须与后端 `render_template` 对齐；空变量折叠、非法字符替换、首尾点与空格清理、UTF-8 255 字节截断、多集 `episode_end` 提醒都要覆盖。
- 命令面板动作只包括：页面跳转、切换媒体库、当前页面所属媒体库的“开始扫描 / 自动匹配 / 生成计划”。当前页面没有媒体库时不显示该组。
- 移动端底部工作栏固定四项：审核 / 计划 / 任务 / 更多；更多打开底部抽屉，包含仪表盘、媒体库、媒体源端点、设置、登出。
- 移动端表格卡片化：兑现阶段 1 的留项，在 `base.css` 增加共享 `.data-table--cards` 规则，应用到媒体源、媒体库、任务、计划、账本、库详情概览表格；剧集表使用同一规则。触控目标 ≥ 44px。
- 视觉基线只覆盖登录页、审核工作台、计划账本三张，在 `assets.spec.ts` 的真实数据流程中截取；动态相对时间与活动条用 mask 处理。

## Review Focus

1. **秘密字段泄漏或误清除**：设置页保存后 DOM 与响应体都不能出现明文；未修改的秘密字段不能被提交；清除必须发送空字符串。Task 3 的组件测试覆盖。
2. **模板本地渲染与后端漂移**：空变量、非法字符、多集结束集号、超长 UTF-8、路径分隔符必须与后端一致；任何一项不一致会导致生成的计划文件名与预览不符。Task 7 的 10 个样例测试覆盖。
3. **剧集标签 URL 组合**：`state × q × page × page_size × series` 可叠加；刷新后恢复；筛选变化重置到第 1 页并关闭抽屉；非法值回落默认。Task 5 覆盖。
4. **只读媒体库的误禁用**：只读库仍可扫描、匹配、编辑排除规则 / 模板；删除只在有运行中任务时禁用。Task 4 / 6 / 7 覆盖。
5. **命令面板出现不可用动作**：没有当前媒体库时不显示扫描 / 匹配 / 计划；只读库不显示“执行”（本阶段本就没有执行命令）。Task 8 覆盖。
6. **axe 与截图基线**：动态相对时间、活动条、Toast 会让截图抖动；axe 违规必须逐项修复而不是关闭规则。Task 10 / 11 覆盖。

---

## 文件结构

```
frontend/src/
  api/
    settings.ts                    # 新增：设置读取 / 更新
    system.ts                      # 新增：/healthz
    cache.ts                       # 新增：缓存清理
    auth.ts                        # 扩展：修改密码
    query-keys.ts                  # 扩展：settings / health / authStatus
  domain/
    settings.ts                    # 新增：Settings 运行时 schema 与类型
    health.ts                      # 新增：HealthStatus schema
  lib/
    settings.ts                    # 新增：表单草稿与 PATCH diff
    library-tabs.ts                # 新增：标签枚举、URL 解析
    library-series-filters.ts      # 新增：剧集标签 URL 筛选
    library-exclusions.ts          # 新增：排除规则默认值与 PATCH
    template-render.ts             # 新增：后端模板渲染的 TS 复刻
    commands.ts                    # 新增：命令面板条目与过滤
  components/
    settings/
      SettingsSection.vue          # 设置页分节容器
      SecretField.vue              # 秘密字段：已配置 / 替换 / 清除
      ProviderSettingsForm.vue     # TMDB + Bangumi
      ProxySettingsForm.vue        # 代理
      CacheSettings.vue            # 缓存清理
      AccountSettings.vue          # 用户名 / 改密 / 登出
      AppearanceSettings.vue       # 主题 / 密度
      SystemSettings.vue           # 健康 / 版本 / 鉴权
    libraries/
      LibraryTabs.vue              # 六标签导航
      ExclusionsEditor.vue         # 排除规则表单
      TemplateEditor.vue           # 命名模板编辑器 + 本地预览
      DangerZone.vue               # 删除媒体库
    media/
      SeriesTable.vue              # 剧集表格 + 筛选 + 分页
    shell/
      CommandPalette.vue           # ⌘K 命令面板
      ShortcutsDialog.vue          # ? 快捷键说明
      MobileTabBar.vue             # 移动端底部工作栏
  pages/
    SettingsPage.vue               # /settings
    LibraryDetailPage.vue          # 重构为标签页
    ReviewPage.vue                 # 支持 ?auto_match=1
  router/index.ts                  # /settings 路由
  navigation.ts                    # 系统分组
  components/shell/AppShell.vue    # 挂载命令面板 / 快捷键 / 移动底栏
  components/shell/TopStrip.vue    # 命令面板入口
  components/shell/UserMenu.vue    # 设置链接
  components/shell/SidebarNav.vue  # 系统分组渲染（结构已支持）
  i18n/zh-CN.json                  # 阶段 5 文案
frontend/scripts/check-bundle-budget.mjs  # 审核 / 计划 chunk 预算
frontend/tests/e2e/a11y.ts         # axe 断言辅助
frontend/tests/e2e/assets.spec.ts  # axe / 截图 / 移动底栏断言
frontend/tests/e2e/screenshots/    # 三张基线 PNG
docs/frontend-design.md            # 实现状态
README.md                          # 阶段 5 说明
```

---

### Task 1: 设置 / 健康 / 缓存契约、i18n 与查询键

**Files:**
- Create: `frontend/src/domain/settings.ts`
- Create: `frontend/src/domain/health.ts`
- Create: `frontend/src/api/settings.ts`
- Create: `frontend/src/api/system.ts`
- Create: `frontend/src/api/cache.ts`
- Modify: `frontend/src/api/auth.ts`
- Modify: `frontend/src/api/query-keys.ts`
- Modify: `frontend/src/i18n/zh-CN.json`
- Test: `frontend/tests/unit/domain-settings.spec.ts`
- Test: `frontend/tests/unit/api-settings.spec.ts`
- Test: `frontend/tests/unit/api-system.spec.ts`
- Test: `frontend/tests/unit/api-cache.spec.ts`
- Test: `frontend/tests/unit/api-auth.spec.ts`
- Test: `frontend/tests/unit/api-query-keys.spec.ts`
- Test: `frontend/tests/unit/i18n-stage5.spec.ts`

**Interfaces:**
- Produces: `settingsSchema`、`Settings`、`tmdbSettingsSchema`、`bangumiSettingsSchema`、`proxySettingsSchema`。
- Produces: `healthStatusSchema`、`HealthStatus = { status: "ok" | "degraded"; database: "ok" | "unavailable" }`。
- Produces: `getSettings(): Promise<Settings>`、`updateSettings(body: SettingsUpdate): Promise<Settings>`、`SettingsUpdate`（来自 `components["schemas"]["SettingsUpdate"]`）。
- Produces: `getHealth(): Promise<HealthStatus>`。
- Produces: `CacheProvider = "tmdb" | "bangumi"`、`clearProviderCache(provider?: CacheProvider): Promise<number>`。
- Produces: `changePassword(currentPassword: string, newPassword: string): Promise<void>`。
- Produces: `queryKeys.settings`、`queryKeys.health`、`queryKeys.authStatus`。
- Consumes: `request`、`parseResponse`、`normalizeError`、`api`。

- [ ] **Step 1: 写领域 schema 的失败测试**

`frontend/tests/unit/domain-settings.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { settingsSchema } from "@/domain/settings";

const payload = {
  tmdb: {
    api_key_configured: true,
    bearer_token_configured: false,
    base_url: "https://api.themoviedb.org/3",
    language: "zh-CN",
    fallback_language: "en-US",
  },
  bangumi: {
    access_token_configured: false,
    user_agent: "media-scraper/0.1 (self-hosted)",
    base_url: "https://api.bgm.tv/v0",
  },
  proxy: { http_proxy_configured: false, no_proxy: "localhost,127.0.0.1" },
};

describe("settings schema", () => {
  it("parses the settings contract and keeps unknown fields", () => {
    const parsed = settingsSchema.parse({ ...payload, future: { enabled: true } });
    expect(parsed.tmdb.api_key_configured).toBe(true);
    expect(parsed.bangumi.user_agent).toContain("media-scraper");
    expect((parsed as Record<string, unknown>).future).toEqual({ enabled: true });
  });

  it("rejects a payload missing a required section", () => {
    expect(() => settingsSchema.parse({ tmdb: payload.tmdb })).toThrow();
  });
});
```

`frontend/tests/unit/api-system.spec.ts`：

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { NETWORK_ERROR_CODE } from "@/api/normalize";
import { getHealth } from "@/api/system";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => vi.unstubAllGlobals());

describe("health api", () => {
  it("returns ok", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ status: "ok", database: "ok" })),
    );
    await expect(getHealth()).resolves.toEqual({ status: "ok", database: "ok" });
  });

  it("returns degraded on 503", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({ status: "degraded", database: "unavailable" }, 503),
      ),
    );
    await expect(getHealth()).resolves.toEqual({
      status: "degraded",
      database: "unavailable",
    });
  });

  it("wraps network failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    await expect(getHealth()).rejects.toMatchObject({ code: NETWORK_ERROR_CODE });
  });
});
```

`frontend/tests/unit/api-cache.spec.ts`：

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { clearProviderCache } from "@/api/cache";
import { setCsrfToken } from "@/api/client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => setCsrfToken(""));

describe("cache api", () => {
  it("sends an empty body to clear all providers and returns the count", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ code: 0, data: { cleared: 12 } }));
    vi.stubGlobal("fetch", fetchMock);
    setCsrfToken("csrf");

    await expect(clearProviderCache()).resolves.toBe(12);
    const [, init] = fetchMock.mock.calls[0];
    expect(JSON.parse(init.body)).toEqual({});
    expect(init.headers.get("X-CSRF-Token")).toBe("csrf");
  });

  it("sends the chosen provider", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ code: 0, data: { cleared: 3 } }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(clearProviderCache("tmdb")).resolves.toBe(3);
    const [, init] = fetchMock.mock.calls[0];
    expect(JSON.parse(init.body)).toEqual({ provider: "tmdb" });
  });
});
```

`frontend/tests/unit/api-settings.spec.ts`：覆盖 `GET /api/v1/settings` 解包、`PATCH` 只发送传入字段并携带 CSRF、以及 400 业务错误转 `AppError`。参照 `tests/unit/api-auth.spec.ts` 的 `jsonResponse` 模式。

- [ ] **Step 2: 运行测试，确认失败**

Run: `pnpm exec vitest run tests/unit/domain-settings.spec.ts tests/unit/api-system.spec.ts tests/unit/api-cache.spec.ts tests/unit/api-settings.spec.ts`
Expected: FAIL，报找不到 `@/domain/settings`、`@/api/system`、`@/api/cache`、`@/api/settings`。

- [ ] **Step 3: 实现领域模型与 API**

`frontend/src/domain/settings.ts` 使用 `z.looseObject`，四个 schema 的字段与 `frontend/src/api/schema.d.ts` 的 `SettingsOut` 一致；`Settings` 用 `z.infer`。

`frontend/src/domain/health.ts`：

```ts
export const healthStatusSchema = z.looseObject({
  status: z.enum(["ok", "degraded"]),
  database: z.enum(["ok", "unavailable"]),
});
export type HealthStatus = z.infer<typeof healthStatusSchema>;
```

`frontend/src/api/settings.ts` 导出 `SettingsUpdate = components["schemas"]["SettingsUpdate"]`，两个函数均用 `parseResponse(settingsSchema, await request<unknown>(...))`。

`frontend/src/api/system.ts`：`api.GET("/healthz")` 对 2xx 与 503 都取 `result.data ?? result.error`，用 `parseResponse(healthStatusSchema, ...)`，`catch` 后 `throw normalizeError(error)`。

`frontend/src/api/cache.ts`：`api.POST("/api/v1/cache/clear", { body: provider ? { provider } : {} })`，用 `request<{ cleared: number }>` 解包后返回 `cleared`。

`frontend/src/api/auth.ts` 增加 `changePassword`，body 为 `{ current_password, new_password }`，返回 `void`。

`frontend/src/api/query-keys.ts` 增加 `settings: ["settings"]`、`health: ["health"]`、`authStatus: ["auth", "status"]`。

- [ ] **Step 4: 补齐阶段 5 全部 i18n key**

在 `frontend/src/i18n/zh-CN.json` 增加以下 key（值用中文，语气按 §9.3；不要写死组件文案）：

```text
settings.title, settings.description, settings.loading, settings.loadError, settings.saveError
settings.sections.account, settings.sections.providers, settings.sections.proxy, settings.sections.cache,
settings.sections.appearance, settings.sections.system, settings.sections.about
settings.account.username, settings.account.passwordTitle, settings.account.passwordHint,
settings.account.currentPassword, settings.account.newPassword, settings.account.confirmPassword,
settings.account.changePassword, settings.account.passwordChanged, settings.account.passwordMismatch,
settings.account.passwordTooShort, settings.account.currentPasswordRequired, settings.account.logout,
settings.providers.tmdb, settings.providers.bangumi, settings.providers.configured,
settings.providers.notConfigured, settings.providers.replace, settings.providers.clear,
settings.providers.cancelReplace, settings.providers.undoClear, settings.providers.willClear,
settings.providers.secretHint, settings.providers.keepHint, settings.providers.envHint,
settings.providers.save, settings.providers.saved, settings.providers.tmdbApiKey,
settings.providers.tmdbBearer, settings.providers.tmdbBaseUrl, settings.providers.tmdbLanguage,
settings.providers.tmdbFallbackLanguage, settings.providers.bangumiToken,
settings.providers.bangumiUserAgent, settings.providers.bangumiBaseUrl,
settings.proxy.httpProxy, settings.proxy.noProxy, settings.proxy.note,
settings.cache.title, settings.cache.provider, settings.cache.all, settings.cache.tmdb,
settings.cache.bangumi, settings.cache.clear, settings.cache.cleared, settings.cache.note,
settings.appearance.theme, settings.appearance.themeSystem, settings.appearance.themeDark,
settings.appearance.themeLight, settings.appearance.density, settings.appearance.densityCompact,
settings.appearance.densityComfortable, settings.appearance.note,
settings.system.health, settings.system.healthOk, settings.system.healthDegraded,
settings.system.refresh, settings.system.version, settings.system.auth,
settings.system.authEnabled, settings.system.authDisabled, settings.system.authDisabledBody,
settings.about.body, settings.about.license
library.tabNav, library.tabs.overview, library.tabs.series, library.tabs.exclusions,
library.tabs.templates, library.tabs.plans, library.tabs.danger
library.autoMatch, library.autoMatchTitle, library.autoMatchBody, library.autoMatchConfirm,
library.autoMatchStarted, library.deleteRunning, library.planLimit
library.series.total, library.series.pagination, library.series.previous, library.series.next,
library.series.pageSize, library.series.searchPlaceholder, library.series.filterAll,
library.series.emptyTitle, library.series.emptyBody, library.series.loading, library.series.review,
library.series.openDetail, library.series.columns.poster, library.series.columns.title,
library.series.columns.state, library.series.columns.confidence, library.series.columns.provider,
library.series.columns.seasons, library.series.columns.lastScraped, library.series.columns.actions
library.exclusions.title, library.exclusions.description, library.exclusions.defaultsNote,
library.exclusions.extensions, library.exclusions.dirs, library.exclusions.keywords,
library.exclusions.globs, library.exclusions.minSize, library.exclusions.add,
library.exclusions.addPlaceholder, library.exclusions.remove, library.exclusions.default,
library.exclusions.minSizeUnit, library.exclusions.save, library.exclusions.saved,
library.exclusions.mobileHint, library.exclusions.invalidSize
library.templates.modeRename, library.templates.modeArchive, library.templates.variables,
library.templates.insert, library.templates.preview, library.templates.previewLabel,
library.templates.sample, library.templates.otherMediaTypes, library.templates.warningMulti,
library.templates.warningEmpty, library.templates.warningSlash, library.templates.warningUnknown,
library.templates.invalidUnknown, library.templates.invalidEmpty, library.templates.invalidSlash,
library.templates.save, library.templates.saved, library.templates.reset,
library.templates.mobileHint, library.templates.placeholder
library.danger.title, library.danger.description, library.danger.delete, library.danger.deleteRunning
command.trigger, command.title, command.description, command.placeholder, command.empty,
command.groups.go, command.groups.libraries, command.groups.actions,
command.items.dashboard, command.items.review, command.items.plans, command.items.tasks,
command.items.libraries, command.items.sources, command.items.settings,
command.items.scan, command.items.autoMatch, command.items.generatePlan
shortcuts.title, shortcuts.description, shortcuts.group.global, shortcuts.group.review,
shortcuts.openPalette, shortcuts.focusSearch, shortcuts.queueNext, shortcuts.queuePrev,
shortcuts.openItem, shortcuts.lock, shortcuts.scrape, shortcuts.close, shortcuts.help
mobile.more, mobile.menu, mobile.close
```

`frontend/tests/unit/i18n-stage5.spec.ts` 用 `i18n.global.te` 逐项断言上面列出的 key 都存在；可参照 `tests/unit/i18n-stage4.spec.ts`。

- [ ] **Step 5: 运行测试，确认通过**

Run: `pnpm exec vitest run tests/unit/domain-settings.spec.ts tests/unit/api-system.spec.ts tests/unit/api-cache.spec.ts tests/unit/api-settings.spec.ts tests/unit/api-auth.spec.ts tests/unit/api-query-keys.spec.ts tests/unit/i18n-stage5.spec.ts`
Expected: PASS。

- [ ] **Step 6: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/src/domain/settings.ts frontend/src/domain/health.ts \
  frontend/src/api/settings.ts frontend/src/api/system.ts frontend/src/api/cache.ts \
  frontend/src/api/auth.ts frontend/src/api/query-keys.ts frontend/src/i18n/zh-CN.json \
  frontend/tests/unit/domain-settings.spec.ts frontend/tests/unit/api-settings.spec.ts \
  frontend/tests/unit/api-system.spec.ts frontend/tests/unit/api-cache.spec.ts \
  frontend/tests/unit/api-auth.spec.ts frontend/tests/unit/api-query-keys.spec.ts \
  frontend/tests/unit/i18n-stage5.spec.ts
git commit -m "feat(frontend): add settings and health contracts"
```

---

### Task 2: 设置页外壳、账户、外观、系统与导航

**Files:**
- Create: `frontend/src/pages/SettingsPage.vue`
- Create: `frontend/src/components/settings/SettingsSection.vue`
- Create: `frontend/src/components/settings/AccountSettings.vue`
- Create: `frontend/src/components/settings/AppearanceSettings.vue`
- Create: `frontend/src/components/settings/SystemSettings.vue`
- Modify: `frontend/src/router/index.ts`
- Modify: `frontend/src/navigation.ts`
- Modify: `frontend/src/components/shell/UserMenu.vue`
- Modify: `frontend/src/components/base/SegmentedControl.vue`
- Test: `frontend/tests/component/settings-page.spec.ts`
- Test: `frontend/tests/component/segmented-control.spec.ts`（扩展 testid 断言）
- Test: `frontend/tests/unit/router-settings.spec.ts`
- Test: `frontend/tests/component/user-menu.spec.ts`（若已有则扩展）

**Interfaces:**
- Produces: `SettingsPage.vue` 默认导出；路由名 `settings`，路径 `/settings`。
- Produces: `SettingsSection.vue` props `{ id: string; title: string; description?: string }`，默认插槽渲染内容。
- Produces: `AccountSettings.vue` 无 emits；内部使用 `session.user`、`session.authDisabled`、`session.logout()`、`changePassword`。
- Produces: `AppearanceSettings.vue` 使用 `useUiStore()` 的 `themePreference` / `density` / `setTheme` / `setDensity`。
- Produces: `SystemSettings.vue` props `{ status: HealthStatus | null; loading: boolean; error: AppError | null }`，emits `refresh`。
- Consumes: `getHealth`、`getAuthStatus`、`changePassword`、`useSessionStore`、`useUiStore`、设置文案 key。

- [ ] **Step 1: 写设置页的失败测试**

`frontend/tests/component/settings-page.spec.ts` 的骨架与断言：

```ts
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { i18n } from "@/i18n";
import SettingsPage from "@/pages/SettingsPage.vue";
import { useSessionStore } from "@/stores/session";
import { useUiStore } from "@/stores/ui";

vi.mock("@/api/system", () => ({ getHealth: vi.fn() }));
vi.mock("@/api/auth", () => ({ getAuthStatus: vi.fn(), changePassword: vi.fn() }));

const systemApi = await import("@/api/system");
const authApi = await import("@/api/auth");

function mountPage() {
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/settings", name: "settings", component: SettingsPage }],
  });
  return mount(SettingsPage, {
    global: {
      plugins: [pinia, i18n, router, [VueQueryPlugin, { queryClient: new QueryClient() }]],
    },
  });
}

beforeEach(() => {
  vi.mocked(systemApi.getHealth).mockResolvedValue({ status: "ok", database: "ok" });
  vi.mocked(authApi.getAuthStatus).mockResolvedValue({
    setup_required: false,
    auth_disabled: false,
    version: "0.1.0",
  });
});

describe("settings page", () => {
  it("renders every section with the current user and version", async () => {
    const wrapper = mountPage();
    const session = useSessionStore();
    session.applyAuth({
      user: { id: 1, username: "admin", created_at_ms: 1 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
    await flushPromises();
    expect(wrapper.get("[data-testid='settings-account']").text()).toContain("admin");
    expect(wrapper.get("[data-testid='settings-system']").text()).toContain("0.1.0");
    for (const id of ["providers", "proxy", "cache", "appearance", "about"]) {
      expect(wrapper.find(`[data-testid='settings-${id}']`).exists()).toBe(true);
    }
  });

  it("shows the auth-disabled warning", async () => {
    vi.mocked(authApi.getAuthStatus).mockResolvedValue({
      setup_required: false,
      auth_disabled: true,
      version: "0.1.0",
    });
    const wrapper = mountPage();
    await flushPromises();
    expect(wrapper.text()).toContain("鉴权已关闭");
  });

  it("shows the degraded database state", async () => {
    vi.mocked(systemApi.getHealth).mockResolvedValue({
      status: "degraded",
      database: "unavailable",
    });
    const wrapper = mountPage();
    await flushPromises();
    expect(wrapper.get("[data-testid='settings-health']").text()).toContain("不可用");
  });

  it("changes the theme and density through the ui store", async () => {
    const wrapper = mountPage();
    const ui = useUiStore();
    await wrapper.get("[data-testid='theme-dark']").trigger("click");
    expect(ui.themePreference).toBe("dark");
    await wrapper.get("[data-testid='density-comfortable']").trigger("click");
    expect(ui.density).toBe("comfortable");
  });

  it("validates password change before calling the API", async () => {
    const wrapper = mountPage();
    await wrapper.get("[data-testid='password-current']").setValue("old-password");
    await wrapper.get("[data-testid='password-new']").setValue("short");
    await wrapper.get("[data-testid='password-confirm']").setValue("short");
    await wrapper.get("[data-testid='password-submit']").trigger("click");
    expect(wrapper.text()).toContain("至少需要 8 个字符");
    expect(authApi.changePassword).not.toHaveBeenCalled();

    await wrapper.get("[data-testid='password-new']").setValue("new-password");
    await wrapper.get("[data-testid='password-confirm']").setValue("different");
    await wrapper.get("[data-testid='password-submit']").trigger("click");
    expect(wrapper.text()).toContain("两次输入的密码不一致");
    expect(authApi.changePassword).not.toHaveBeenCalled();
  });

  it("calls changePassword and shows success", async () => {
    vi.mocked(authApi.changePassword).mockResolvedValue(undefined);
    const wrapper = mountPage();
    await wrapper.get("[data-testid='password-current']").setValue("old-password");
    await wrapper.get("[data-testid='password-new']").setValue("new-password");
    await wrapper.get("[data-testid='password-confirm']").setValue("new-password");
    await wrapper.get("[data-testid='password-submit']").trigger("click");
    await flushPromises();
    expect(authApi.changePassword).toHaveBeenCalledWith("old-password", "new-password");
    expect(wrapper.text()).toContain("密码已修改");
  });
});
```

`frontend/tests/unit/router-settings.spec.ts`：断言 `routes` 中存在 `path: "/settings"`、`name: "settings"`；`navSections` 的 `nav.system` 分组包含 `settings`，路径 `/settings`。

- [ ] **Step 2: 运行测试，确认失败**

Run: `pnpm exec vitest run tests/component/settings-page.spec.ts tests/unit/router-settings.spec.ts`
Expected: FAIL，报找不到 `@/pages/SettingsPage.vue` 或路由 / 导航断言失败。

- [ ] **Step 3: 实现页面外壳与三个分节**

`SettingsPage.vue`：
- 用 `useQuery` 读取 `getHealth`（key `queryKeys.health`）与 `getAuthStatus`（key `queryKeys.authStatus`）。
- `computed` 把错误转为 `AppError`；加载时显示 `common.loading`。
- 模板：`<h1>{{ t("settings.title") }}</h1>` + `<p>` 描述；按顺序渲染 `SettingsSection`：
  - `id="account"` → `AccountSettings`
  - `id="providers"` / `id="proxy"` / `id="cache"` → 先放占位 `<p>{{ t("settings.loading") }}</p>`，Task 3 替换为真实组件
  - `id="appearance"` → `AppearanceSettings`
  - `id="system"` → `SystemSettings`，传入健康查询状态与 `@refresh="healthQuery.refetch()"`
  - `id="about"` → 关于文本与许可证说明
- 每个外层容器带 `data-testid="settings-<id>"`。

`SettingsSection.vue`：`<section :id="id" :data-testid="'settings-' + id">`，`h2` + 可选描述 + 默认插槽。

`AccountSettings.vue`：
- 显示 `session.user?.username ?? "—"`。
- 改密表单三个 `AppInput`（`type="password"`、`autocomplete="off"`），id / testid 为 `password-current` / `password-new` / `password-confirm`；提交按钮 `password-submit`。
- 校验顺序：当前密码必填 → 新密码 ≥ 8 → 两次一致；错误用 `Field` 的 `error` 展示；成功后清空并 toast `settings.account.passwordChanged`；失败用 `translateError`。
- 登出按钮调用 `session.logout()` 后 `router.push({ name: "login" })`；`authDisabled` 时隐藏。
- `authDisabled` 时在账户区顶部显示警告行（与系统区一致）。

`AppearanceSettings.vue`：用 `SegmentedControl` 分别渲染主题（system/dark/light）与密度（compact/comfortable），`name` 唯一，直接调用 `ui.setTheme` / `ui.setDensity`。为让选项可测试，给 `SegmentedControl` 增加可选 prop `testIdPrefix?: string`，在每个 `<label>` 上输出 `:data-testid="testIdPrefix ? \`${testIdPrefix}-${option.value}\` : undefined"`；本组件传 `testIdPrefix="theme"` 与 `testIdPrefix="density"`。`SegmentedControl` 的既有测试保持不变，新增的一条断言覆盖 testid。

`SystemSettings.vue`：
- 健康行 `data-testid="settings-health"`：`status === "ok"` → `settings.system.healthOk`；`degraded` → `settings.system.healthDegraded`；错误显示 `ErrorState`；刷新按钮 emit `refresh`。
- 版本行显示 `authStatus.version`；鉴权行显示开启 / 已关闭；`auth_disabled` 为 true 时显示持续警告 `settings.system.authDisabledBody`。

- [ ] **Step 4: 接入路由与导航**

- `router/index.ts` 在 `AppShell` children 中加入 `/settings`，懒加载 `SettingsPage.vue`，`meta.titleKey = "nav.settings"`。
- `navigation.ts` 第三组 `key: "nav.system"`，包含 `{ name: "settings", labelKey: "nav.settings", icon: Settings, path: "/settings" }`（从 `@lucide/vue` 引入 `Settings`）。
- `UserMenu.vue` 把禁用的 `<p>` 换成 `<RouterLink :to="{ name: 'settings' }">`，testid `user-settings`。

- [ ] **Step 5: 运行测试，确认通过**

Run: `pnpm exec vitest run tests/component/settings-page.spec.ts tests/unit/router-settings.spec.ts tests/component/user-menu.spec.ts`
Expected: PASS。

- [ ] **Step 6: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/src/pages/SettingsPage.vue frontend/src/components/settings \
  frontend/src/router/index.ts frontend/src/navigation.ts \
  frontend/src/components/shell/UserMenu.vue frontend/src/components/base/SegmentedControl.vue \
  frontend/tests/component/settings-page.spec.ts frontend/tests/unit/router-settings.spec.ts \
  frontend/tests/component/segmented-control.spec.ts frontend/tests/component/user-menu.spec.ts
git commit -m "feat(frontend): add settings page shell and navigation"
```

---

### Task 3: 元数据源、代理与缓存设置

**Files:**
- Create: `frontend/src/lib/settings.ts`
- Create: `frontend/src/components/settings/SecretField.vue`
- Create: `frontend/src/components/settings/ProviderSettingsForm.vue`
- Create: `frontend/src/components/settings/ProxySettingsForm.vue`
- Create: `frontend/src/components/settings/CacheSettings.vue`
- Modify: `frontend/src/pages/SettingsPage.vue`
- Test: `frontend/tests/unit/settings-diff.spec.ts`
- Test: `frontend/tests/component/provider-settings.spec.ts`
- Test: `frontend/tests/component/cache-settings.spec.ts`

**Interfaces:**
- Produces: `SettingsDraft`、`draftFromSettings(settings: Settings): SettingsDraft`、`diffSettings(original: Settings, draft: SettingsDraft): SettingsUpdate`。
- Produces: `SecretField.vue` props `{ id: string; label: string; configured: boolean; hint?: string; textarea?: boolean }`，`modelValue: string | null`（`null` = 保持不变，`""` = 清除，其他 = 替换），emits `update:modelValue`。
- Produces: `ProviderSettingsForm.vue` props `{ settings: Settings }`，emits `saved: [Settings]`。
- Produces: `ProxySettingsForm.vue` props `{ settings: Settings }`，emits `saved: [Settings]`。
- Produces: `CacheSettings.vue` 无 props。
- Consumes: `getSettings`、`updateSettings`、`clearProviderCache`、`useToastStore`、`translateError`。

**SettingsDraft 定义（精确）：**

```ts
export interface SettingsDraft {
  tmdbApiKey: string | null;
  tmdbBearerToken: string | null;
  tmdbBaseUrl: string;
  tmdbLanguage: string;
  tmdbFallbackLanguage: string;
  bangumiAccessToken: string | null;
  bangumiUserAgent: string;
  bangumiBaseUrl: string;
  httpProxy: string | null;
  noProxy: string;
}
```

`diffSettings` 规则：`null` 省略；`""` 提交空字符串（清除）；非空字符串提交新值；非秘密字段仅在与 `original` 对应字段不同时提交（包括空字符串）。

- [ ] **Step 1: 写 diff 的失败测试**

`frontend/tests/unit/settings-diff.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import type { Settings } from "@/domain/settings";
import { diffSettings } from "@/lib/settings";

const settings: Settings = {
  tmdb: {
    api_key_configured: true,
    bearer_token_configured: true,
    base_url: "https://api.themoviedb.org/3",
    language: "zh-CN",
    fallback_language: "en-US",
  },
  bangumi: {
    access_token_configured: true,
    user_agent: "media-scraper/0.1",
    base_url: "https://api.bgm.tv/v0",
  },
  proxy: { http_proxy_configured: true, no_proxy: "localhost" },
};

describe("diffSettings", () => {
  it("omits untouched secrets and unchanged fields", () => {
    expect(
      diffSettings(settings, {
        tmdbApiKey: null,
        tmdbBearerToken: null,
        tmdbBaseUrl: settings.tmdb.base_url,
        tmdbLanguage: settings.tmdb.language,
        tmdbFallbackLanguage: settings.tmdb.fallback_language,
        bangumiAccessToken: null,
        bangumiUserAgent: settings.bangumi.user_agent,
        bangumiBaseUrl: settings.bangumi.base_url,
        httpProxy: null,
        noProxy: settings.proxy.no_proxy,
      }),
    ).toEqual({});
  });

  it("sends empty strings for cleared secrets and changed non-secrets", () => {
    expect(
      diffSettings(settings, {
        tmdbApiKey: "",
        tmdbBearerToken: "new-token",
        tmdbBaseUrl: "",
        tmdbLanguage: "ja-JP",
        tmdbFallbackLanguage: settings.tmdb.fallback_language,
        bangumiAccessToken: null,
        bangumiUserAgent: "",
        bangumiBaseUrl: settings.bangumi.base_url,
        httpProxy: "",
        noProxy: "",
      }),
    ).toEqual({
      tmdb_api_key: "",
      tmdb_bearer_token: "new-token",
      tmdb_base_url: "",
      tmdb_language: "ja-JP",
      bangumi_user_agent: "",
      http_proxy: "",
      no_proxy: "",
    });
  });
});
```

`frontend/tests/component/provider-settings.spec.ts` 的核心断言：

```ts
vi.mock("@/api/settings", () => ({ updateSettings: vi.fn() }));

it("never renders a configured secret and only sends the replacement", async () => {
  vi.mocked(settingsApi.updateSettings).mockResolvedValue({ ...settings, tmdb: { ...settings.tmdb, api_key_configured: true } });
  const wrapper = mount(ProviderSettingsForm, { props: { settings } });
  expect(wrapper.text()).toContain("已配置");
  expect(wrapper.find("input[type='password']").exists()).toBe(false);

  await wrapper.get("[data-testid='tmdb-api-key-replace']").trigger("click");
  await wrapper.get("[data-testid='tmdb-api-key-input']").setValue("secret-value");
  await wrapper.get("[data-testid='providers-save']").trigger("click");
  await flushPromises();
  expect(settingsApi.updateSettings).toHaveBeenCalledWith({ tmdb_api_key: "secret-value" });
  expect(wrapper.html()).not.toContain("secret-value");
});

it("clears a configured secret with an empty string", async () => {
  vi.mocked(settingsApi.updateSettings).mockResolvedValue({
    ...settings,
    tmdb: { ...settings.tmdb, api_key_configured: false },
  });
  const wrapper = mount(ProviderSettingsForm, { props: { settings } });
  await wrapper.get("[data-testid='tmdb-api-key-clear']").trigger("click");
  await wrapper.get("[data-testid='providers-save']").trigger("click");
  await flushPromises();
  expect(settingsApi.updateSettings).toHaveBeenCalledWith({ tmdb_api_key: "" });
});
```

`frontend/tests/component/cache-settings.spec.ts`：清空全部时 body 无 provider、选择 TMDB 时带 provider、成功显示 `已清理 12 条缓存`、失败显示业务错误、提交中禁用。

- [ ] **Step 2: 运行测试，确认失败**

Run: `pnpm exec vitest run tests/unit/settings-diff.spec.ts tests/component/provider-settings.spec.ts tests/component/cache-settings.spec.ts`
Expected: FAIL，报找不到 `@/lib/settings` / 组件。

- [ ] **Step 3: 实现 diff 与秘密字段**

`frontend/src/lib/settings.ts` 按上面的 `SettingsDraft` 与规则实现 `draftFromSettings` / `diffSettings`；秘密字段在 draft 中初始为 `null`。

`SecretField.vue`：
- 状态：`configured` 且 `modelValue === null` → 显示“已配置” + “替换” + “清除”；`modelValue === ""` → 显示“将清除” + “撤销清除”；否则显示密码输入框 +（若原为已配置）“取消替换”。
- testid：`<id>-replace`、`<id>-clear`、`<id>-undo-clear`、`<id>-input`。
- `textarea` 为 true 时用 `<textarea>`（Bangumi User-Agent 用普通 input 即可，此属性可省略；不为 YAGNI 增加）。
- 输入 `autocomplete="off"`，`spellcheck="false"`；不设置 `value` 为任何秘密明文。

- [ ] **Step 4: 实现三个设置分节并接入设置页**

`ProviderSettingsForm.vue`：
- 用 `draftFromSettings(props.settings)` 初始化 draft；`watch(() => props.settings, ...)` 重新初始化。
- TMDB：API Key / Bearer Token 用 `SecretField`；Base URL / 主语言 / 回退语言用 `Field` + `AppInput`。
- Bangumi：Access Token 用 `SecretField`；User-Agent / Base URL 用 `Field` + `AppInput`。
- 保存按钮 `providers-save`：计算 `diffSettings`；空对象直接 `emit("saved", props.settings)`；否则 `updateSettings(diff)`，成功后 `emit("saved", saved)`、toast `settings.providers.saved`、重置 draft；失败显示 `translateError`。
- User-Agent 为空时阻止保存并提示（后端会拒绝）。

`ProxySettingsForm.vue`：HTTP 代理用 `SecretField`（secret），`no_proxy` 用普通输入；保存逻辑同上，按钮 `proxy-save`。

`CacheSettings.vue`：
- `<select data-testid="cache-provider">`：全部 / TMDB / Bangumi。
- 按钮 `cache-clear`：调用 `clearProviderCache(value === "all" ? undefined : value)`；成功显示 `settings.cache.cleared` 且带数量；失败显示错误；pending 时禁用。

`SettingsPage.vue`：
- 用 `useQuery` 读取 `getSettings`（key `queryKeys.settings`）。
- providers / proxy 分节在加载完成且无错误时渲染真实表单；错误时 `ErrorState` + 重试；保存后 `queryClient.setQueryData(queryKeys.settings, saved)` 并把 `saved` 传给下一个表单（或直接依赖缓存）。
- cache 分节在任意状态都可渲染（它不依赖 settings 数据）。

- [ ] **Step 5: 运行测试，确认通过**

Run: `pnpm exec vitest run tests/unit/settings-diff.spec.ts tests/component/provider-settings.spec.ts tests/component/cache-settings.spec.ts tests/component/settings-page.spec.ts`
Expected: PASS。

- [ ] **Step 6: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/src/lib/settings.ts frontend/src/components/settings \
  frontend/src/pages/SettingsPage.vue \
  frontend/tests/unit/settings-diff.spec.ts \
  frontend/tests/component/provider-settings.spec.ts \
  frontend/tests/component/cache-settings.spec.ts
git commit -m "feat(frontend): wire provider, proxy and cache settings"
```

---

### Task 4: 媒体库详情标签页、概览、计划与危险区

**Files:**
- Create: `frontend/src/lib/library-tabs.ts`
- Create: `frontend/src/components/libraries/LibraryTabs.vue`
- Create: `frontend/src/components/libraries/DangerZone.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`
- Modify: `frontend/tests/component/library-detail-page.spec.ts`
- Test: `frontend/tests/unit/library-tabs.spec.ts`
- Test: `frontend/tests/component/library-tabs.spec.ts`

**Interfaces:**
- Produces: `LIBRARY_TABS = ["overview","series","exclusions","templates","plans","danger"] as const`、`LibraryTab`、`parseLibraryTab(value: unknown): LibraryTab`、`libraryTabLabelKey(tab: LibraryTab): string`、`tabQuery(query: Record<string, unknown>, tab: LibraryTab): Record<string, unknown>`。
- Produces: `LibraryTabs.vue` props `{ modelValue: LibraryTab }`，emits `update:modelValue`；使用 `role="tablist"` 与 `role="tab"`，左右方向键移动焦点，`aria-selected`。
- Produces: `DangerZone.vue` props `{ library: Library; runningTaskCount: number }`，emits `requestDelete: []`；有运行中任务时删除按钮禁用并显示 `library.danger.deleteRunning`，否则 emit `requestDelete`，由页面打开已有的删除确认框并执行删除。
- Consumes: `matchLibrary`（来自 `@/api/series`）、`listPlanSummaries`、`deleteLibrary`、`listTasks`。

- [ ] **Step 1: 写标签工具的失败测试**

`frontend/tests/unit/library-tabs.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import { parseLibraryTab, tabQuery } from "@/lib/library-tabs";

describe("library tabs", () => {
  it("defaults to overview and rejects unknown values", () => {
    expect(parseLibraryTab(undefined)).toBe("overview");
    expect(parseLibraryTab("nope")).toBe("overview");
    expect(parseLibraryTab(["series"])).toBe("overview");
  });

  it("accepts every declared tab", () => {
    for (const tab of ["overview", "series", "exclusions", "templates", "plans", "danger"]) {
      expect(parseLibraryTab(tab)).toBe(tab);
    }
  });

  it("removes the tab parameter for overview and preserves the rest", () => {
    expect(tabQuery({ tab: "series", series: "3" }, "overview")).toEqual({ series: "3" });
    expect(tabQuery({ page: "2" }, "series")).toEqual({ page: "2", tab: "series" });
  });
});
```

`frontend/tests/component/library-tabs.spec.ts`：渲染六个标签、点击发出 `update:modelValue`、当前标签有 `aria-selected="true"`、方向键在标签间移动焦点。

- [ ] **Step 2: 运行测试，确认失败**

Run: `pnpm exec vitest run tests/unit/library-tabs.spec.ts tests/component/library-tabs.spec.ts`
Expected: FAIL，报找不到 `@/lib/library-tabs` / 组件。

- [ ] **Step 3: 实现标签工具与组件**

`lib/library-tabs.ts` 按接口实现；`libraryTabLabelKey` 返回 `` `library.tabs.${tab}` ``；`tabQuery` 复制 query，overview 删除 `tab`，其他设置 `tab`。

`LibraryTabs.vue`：`<div role="tablist" :aria-label="t('library.tabNav')">`，按钮 `role="tab"`、`data-testid="library-tab-<tab>"`、`:aria-selected`、`:tabindex`，点击 emit；`@keydown.left/right` 使用 `LIBRARY_TABS` 循环并 focus 下一个按钮。

- [ ] **Step 4: 重构库详情页**

`LibraryDetailPage.vue`：
- `const tab = computed(() => parseLibraryTab(route.query.tab))`。
- `function changeTab(next: LibraryTab): void { void router.replace({ query: tabQuery(route.query, next) }); }`
- 页头动作（顺序）：开始扫描（`library-scan`，打开 `ScanDialog`）、自动匹配（`library-auto-match`，打开 `ConfirmDialog`）、生成计划（`library-generate-plan`，打开 `PlanCreateDialog`）、编辑（`library-edit`）、删除（`library-delete`）。删除按钮在页头与危险区各一个，均打开同一个 `ConfirmDialog`（危险区里的按钮带 `data-testid="danger-delete"`）。
- 自动匹配：`useMutation({ mutationFn: () => matchLibrary(libraryId) })`；成功 toast `library.autoMatchStarted`、关闭弹窗、失效 `tasksRoot`；确认按钮 `confirm-auto-match`；失败显示错误。只读库不受限制。
- `runningTasksQuery = useQuery({ queryKey: queryKeys.tasks({ library_id: libraryId, status: "running", page_size: 1 }), queryFn: () => listTasks({ library_id: libraryId, status: "running", page_size: 1 }) })`；`runningTaskCount = total`。
- 概览标签：现有统计、最近任务、最近计划内容。最近计划区保留 `library-generate-plan` / `library-all-plans`。
- 计划标签：`plansTabQuery` 使用 `listPlanSummaries({ library_id: libraryId, page_size: 100 })`；渲染计划行（ID、模式、状态、条目数、创建时间）；`total > 100` 时显示 `library.planLimit`；始终显示生成按钮与“全部计划”链接。
- 危险区标签：`DangerZone`，传入 `library` 与 `runningTaskCount`；显示库名、剧集数与只读状态（`ReadOnlyBadge`）；`runningTaskCount > 0` 时删除按钮禁用并显示 `library.danger.deleteRunning`；可用时 emit `requestDelete`，页面用 `@request-delete="openDelete"` 打开页头同一个确认框。确认框仍要求输入库名（`deleteRequiresName` 保持现有逻辑）。
- 标签内容用 `v-if="tab === '...'"`；`series` / `exclusions` / `templates` 先在 Task 4 渲染 `EmptyState` 占位（Task 5–7 替换），避免白屏。
- 现有 `watch(route.query.plan === "new")` 保留。

- [ ] **Step 5: 更新库详情页测试**

`library-detail-page.spec.ts` 增加 / 调整：
- 默认显示概览统计与最近任务；`data-testid="library-tabs"` 存在。
- 点击 `library-tab-danger` 后 URL query 为 `tab=danger` 且危险区可见；编辑标签点击后 URL 恢复为无 `tab`。
- 直接以 `?tab=plans` 挂载时显示计划标签。
- 自动匹配确认后调用 `matchLibrary` 并 toast。
- `runningTaskCount` 为 1 时危险区删除按钮禁用并显示原因；为 0 时可用。
- 只读库仍显示扫描 / 自动匹配 / 生成计划按钮。

- [ ] **Step 6: 运行测试，确认通过**

Run: `pnpm exec vitest run tests/unit/library-tabs.spec.ts tests/component/library-tabs.spec.ts tests/component/library-detail-page.spec.ts`
Expected: PASS。

- [ ] **Step 7: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/src/lib/library-tabs.ts frontend/src/components/libraries/LibraryTabs.vue \
  frontend/src/components/libraries/DangerZone.vue frontend/src/pages/LibraryDetailPage.vue \
  frontend/tests/unit/library-tabs.spec.ts frontend/tests/component/library-tabs.spec.ts \
  frontend/tests/component/library-detail-page.spec.ts
git commit -m "feat(frontend): add library detail tabs and danger zone"
```

---

### Task 5: 剧集标签表格、筛选与抽屉

**Files:**
- Create: `frontend/src/lib/library-series-filters.ts`
- Create: `frontend/src/components/media/SeriesTable.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`
- Test: `frontend/tests/unit/library-series-filters.spec.ts`
- Test: `frontend/tests/component/series-table.spec.ts`
- Test: `frontend/tests/component/library-detail-page.spec.ts`（扩展剧集标签断言）

**Interfaces:**
- Produces: `LIBRARY_PAGE_SIZES = [50, 100, 200] as const`、`LibrarySeriesFilters`、`parseLibrarySeriesFilters(query): LibrarySeriesFilters`、`librarySeriesQuery(filters): Record<string, string | number | undefined>`。
- Produces: `SeriesTable.vue` props `{ series: Series[]; loading: boolean; error: AppError | null; filters: LibrarySeriesFilters; total: number }`，emits `select: [id]`、`change: [patch: Partial<LibrarySeriesFilters>]`、`review: [id]`。
- Consumes: `listSeries`、`getSeries`、`listSeriesFiles`、`scrapeSeries`、`clearSeriesMatch`、`ignoreSeries`、`unignoreSeries`、`SeriesDetailPanel`、`Drawer`、`ConfirmDialog`。

**`LibrarySeriesFilters` 精确定义：**

```ts
export interface LibrarySeriesFilters {
  state: SeriesState | "all";
  q: string;
  page: number;
  page_size: 50 | 100 | 200;
  series: number | null;
}
```

解析规则：`state` 只接受五个 `SeriesState` 或 `all`；`q` 取字符串并 trim；`page` 取正整数否则 1；`page_size` 只接受 50 / 100 / 200 否则 50；`series` 取正整数否则 `null`。序列化只输出非默认值（`state !== "all"`、`q !== ""`、`page !== 1`、`page_size !== 50`、`series !== null`）。

- [ ] **Step 1: 写筛选解析的失败测试**

`frontend/tests/unit/library-series-filters.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import {
  librarySeriesQuery,
  parseLibrarySeriesFilters,
} from "@/lib/library-series-filters";

describe("library series filters", () => {
  it("fills safe defaults for invalid input", () => {
    expect(
      parseLibrarySeriesFilters({
        state: "nope",
        page: "0",
        page_size: "77",
        series: "-1",
        q: 42,
      }),
    ).toEqual({ state: "all", q: "", page: 1, page_size: 50, series: null });
  });

  it("parses every supported field", () => {
    expect(
      parseLibrarySeriesFilters({
        state: "locked",
        q: " Show ",
        page: "3",
        page_size: "200",
        series: "12",
      }),
    ).toEqual({ state: "locked", q: "Show", page: 3, page_size: 200, series: 12 });
  });

  it("serializes only non-default values", () => {
    expect(
      librarySeriesQuery({
        state: "all",
        q: "",
        page: 1,
        page_size: 50,
        series: null,
      }),
    ).toEqual({});
    expect(
      librarySeriesQuery({
        state: "low_confidence",
        q: "show",
        page: 2,
        page_size: 100,
        series: 9,
      }),
    ).toEqual({ state: "low_confidence", q: "show", page: 2, page_size: 100, series: 9 });
  });
});
```

`frontend/tests/component/series-table.spec.ts` 的核心断言：
- 渲染列头（标题 / 匹配状态 / 置信度 / 元数据源 / 季集 / 最后刮削 / 操作）。
- 空列表显示 `library.series.emptyTitle`；错误显示 `ErrorState`；加载显示 `library.series.loading`。
- 点击行 emit `select`；点击“去审核” emit `review` 且不冒泡成 `select`。
- 改变状态筛选 emit `change({ state: "locked", page: 1 })`；改变页大小 emit `change({ page_size: 100, page: 1 })`；点击下一页 emit `change({ page: current + 1 })`。
- 置信度缺失显示 `—`；`provider` 为 null 显示 `—`。

- [ ] **Step 2: 运行测试，确认失败**

Run: `pnpm exec vitest run tests/unit/library-series-filters.spec.ts tests/component/series-table.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现筛选与表格**

`lib/library-series-filters.ts` 按接口实现；`state` 用 `seriesStateSchema.safeParse`。

`SeriesTable.vue`：
- 筛选栏：状态 `<select data-testid="series-state">`（all + 五状态，标签用 `seriesStateLabelKey`）；搜索输入 `series-search`（300ms debounce，参照 `ReviewQueue.vue`）；页大小 `<select data-testid="series-page-size">`。
- `ErrorState` / loading / `EmptyState` 三态；空状态提供“清除筛选”按钮（当有 `q` 或 `state !== "all"` 时）。
- 表格 `data-testid="series-table"`，列头用上面列出的 i18n key；行 `data-testid="series-table-row-<id>"`，点击 emit `select`。
- 海报列用 `PosterFrame`（40×60，`ratio="poster"`）；标题用 `seriesDisplayTitle` + 年份；状态用 `MatchStatePill`；置信度用 `ConfidenceMeter`；元数据源用 `providerLabelKey`；季 / 集数用 `formatCount`（`total_seasons` / `total_episodes`，缺失显示 `—`）；最后刮削用 `RelativeTime`；操作列按钮“去审核” `data-testid="series-review-<id>"`。
- 分页：上一页 / 下一页按钮 `series-prev` / `series-next`、`library.series.pagination`（第 X / Y 页）、`library.series.total`（共 N 条）。
- 移动端（`max-width: 639px`）：隐藏 `thead`，每行 `display: grid`，每个 `td` 加 `data-label` 并用 `::before` 显示列名；行高 ≥ 56px；页面不横向溢出。

- [ ] **Step 4: 接入库详情剧集标签**

`LibraryDetailPage.vue`：
- `const seriesFilters = computed(() => parseLibrarySeriesFilters(route.query))`。
- `seriesQuery = useQuery({ queryKey: computed(() => queryKeys.seriesList(libraryId, listFilters.value)), queryFn: ({ signal }) => listSeries(libraryId, listFilters.value, { signal }), placeholderData: keepPreviousData })`；`listFilters` 只包含服务端支持的 `state`（all 时省略）、`q`、`page`、`page_size`。
- `applySeriesChange(patch: Partial<LibrarySeriesFilters>)`：合并当前筛选，`page = patch.page ?? 1`，`series = patch.page !== undefined ? current.series : null`；用 `router.replace({ query: { ...tabQuery(route.query, "series"), ...librarySeriesQuery(next) } })`；空值键从 query 中删除。
- 行选择：`router.replace({ query: { ...route.query, series: String(id) } })`；关闭抽屉删除 `series`。
- `detailQuery = useQuery({ queryKey: computed(() => queryKeys.series(selectedId ?? 0)), enabled: selectedId !== null })`；`filesQuery` 同理。
- 抽屉：`<Drawer :open="selectedId !== null" placement="right" ...>`，标题用系列显示名；内容 `SeriesDetailPanel`；事件：
  - `scrape` → `scrapeSeries`，toast `review.scrapeStarted`，失效 `tasksRoot`。
  - `clearMatch` → 打开 `ConfirmDialog`（复用 `review.clearMatchTitle` / `review.clearMatchBody`），确认调用 `clearSeriesMatch`，失效 `seriesRoot`。
  - `ignore` / `unignore` → 调用对应 API，失效 `seriesRoot`。
  - `openCandidates` → `router.push({ name: "review", params: { id: libraryId }, query: { series: String(id) } })`。
  - `generatePlan` → 打开 `PlanCreateDialog`。
- 剧集标签在抽屉打开时保持列表可见；点击“去审核”时 `router.push({ name: "review", params: { id: libraryId }, query: { state: filters.state === "all" ? undefined : filters.state, q: filters.q || undefined, series: String(id) } })`。

- [ ] **Step 5: 扩展库详情测试**

在 `library-detail-page.spec.ts` 增加：
- `?tab=series&state=locked&q=Show&page=2&page_size=100` 挂载时，`listSeries` 收到 `{ state: "locked", q: "Show", page: 2, page_size: 100 }`。
- 点击行后 `getSeries` / `listSeriesFiles` 被调用，抽屉出现；切换文件标签显示文件。
- 筛选变化时 router query 更新且 `page` 重置为 1、`series` 被移除。
- 空列表显示空状态；列表错误显示 `ErrorState`。
- 只读库仍显示剧集操作（刮削 / 清除 / 忽略）。

- [ ] **Step 6: 运行测试，确认通过**

Run: `pnpm exec vitest run tests/unit/library-series-filters.spec.ts tests/component/series-table.spec.ts tests/component/library-detail-page.spec.ts`
Expected: PASS。

- [ ] **Step 7: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/src/lib/library-series-filters.ts \
  frontend/src/components/media/SeriesTable.vue frontend/src/pages/LibraryDetailPage.vue \
  frontend/tests/unit/library-series-filters.spec.ts \
  frontend/tests/component/series-table.spec.ts \
  frontend/tests/component/library-detail-page.spec.ts
git commit -m "feat(frontend): add library series tab"
```

---

### Task 6: 排除规则编辑器

**Files:**
- Create: `frontend/src/lib/library-exclusions.ts`
- Create: `frontend/src/components/libraries/ExclusionsEditor.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`
- Test: `frontend/tests/unit/library-exclusions.spec.ts`
- Test: `frontend/tests/component/exclusions-editor.spec.ts`

**Interfaces:**
- Produces: `ExclusionsForm = { extensions: string[]; dirs: string[]; keywords: string[]; globs: string[]; minSizeMb: number }`、`DEFAULT_EXCLUSIONS`、`exclusionsFromLibrary(value: Library["exclusions"]): ExclusionsForm`、`exclusionsPatch(form: ExclusionsForm): NonNullable<LibraryUpdate["exclusions"]>`、`sameExclusions(a: ExclusionsForm, b: ExclusionsForm): boolean`。
- Produces: `ExclusionsEditor.vue` props `{ library: Library }`，emits `saved: [Library]`。
- Consumes: `updateLibrary`、`useToastStore`、`translateError`。

**默认值（与后端 `app/domain/services/exclusions.py` 对齐）：**
- 扩展名：`.mkv` `.mp4` `.avi` `.ts` `.m2ts` `.wmv` `.mov` `.flv` `.webm`
- 目录：`@eaDir` `#recycle` `$RECYCLE.BIN` `System Volume Information`
- 关键字：`sample` `trailer` `预告`
- 通配符：空
- 最小大小：50 MB

`exclusionsPatch` 规则：某个列表与默认列表相同或为空时省略（回退默认）；否则提交该列表。`minSizeMb === 50` 省略，否则 `min_size_bytes = minSizeMb * 1024 * 1024`。这样 `exclusionsPatch(DEFAULT_EXCLUSIONS)` 为 `{}`。

- [ ] **Step 1: 写工具与组件的失败测试**

`frontend/tests/unit/library-exclusions.spec.ts`：

```ts
import { describe, expect, it } from "vitest";
import {
  DEFAULT_EXCLUSIONS,
  exclusionsFromLibrary,
  exclusionsPatch,
  sameExclusions,
} from "@/lib/library-exclusions";

describe("library exclusions", () => {
  it("uses backend defaults for empty exclusions", () => {
    expect(exclusionsFromLibrary({})).toEqual(DEFAULT_EXCLUSIONS);
  });

  it("keeps custom values and converts bytes to MB", () => {
    expect(
      exclusionsFromLibrary({ extensions: [".mkv"], min_size_bytes: 10 * 1024 * 1024 }),
    ).toEqual({
      ...DEFAULT_EXCLUSIONS,
      extensions: [".mkv"],
      minSizeMb: 10,
    });
  });

  it("omits defaults and empty lists from the patch", () => {
    expect(exclusionsPatch(DEFAULT_EXCLUSIONS)).toEqual({});
    expect(exclusionsPatch({ ...DEFAULT_EXCLUSIONS, dirs: [] })).toEqual({});
    expect(
      exclusionsPatch({ ...DEFAULT_EXCLUSIONS, globs: ["*.part"], minSizeMb: 10 }),
    ).toEqual({ globs: ["*.part"], min_size_bytes: 10 * 1024 * 1024 });
  });

  it("compares forms", () => {
    expect(sameExclusions(DEFAULT_EXCLUSIONS, { ...DEFAULT_EXCLUSIONS })).toBe(true);
    expect(sameExclusions(DEFAULT_EXCLUSIONS, { ...DEFAULT_EXCLUSIONS, dirs: [] })).toBe(false);
  });
});
```

`frontend/tests/component/exclusions-editor.spec.ts`：
- 空库显示默认 chips 与 `library.exclusions.defaultsNote`。
- 添加扩展名后 chips 增加；删除后减少。
- 最小大小输入 100 时 PATCH body 为 `{ min_size_bytes: 104857600 }`，且只含 `exclusions`。
- 保存成功 toast `library.exclusions.saved`；失败显示错误。
- 只读库（`effective_writable: false`）仍可编辑并保存。
- 375px 下存在 `library.exclusions.mobileHint`（可通过 `useMediaQuery` 或 CSS 显示，测试只断言文案存在于 DOM/组件逻辑中）。

- [ ] **Step 2: 运行测试，确认失败**

Run: `pnpm exec vitest run tests/unit/library-exclusions.spec.ts tests/component/exclusions-editor.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现工具与编辑器**

`lib/library-exclusions.ts` 按接口实现。`exclusionsFromLibrary`：字段存在（即使是空数组）就用它，否则用默认；`min_size_bytes` 存在则 `Math.round(bytes / 1024 / 1024)`，否则 50。

`ExclusionsEditor.vue`：
- 顶部说明 `library.exclusions.description` 与 `defaultsNote`。
- 五个字段区：扩展名 / 排除目录 / 排除关键字 / 通配符用 `ChipListEditor`（组件内部渲染 chips + 输入 + 添加按钮）；最小大小用数字输入 + `MB`。
- testid：`exclusions-extensions-add`、`exclusions-extensions-input`、`exclusions-chip-<field>-<value>`、`exclusions-chip-remove-<field>-<value>`、`exclusions-min-size`、`exclusions-save`。
- 校验最小大小为正整数，否则显示 `library.exclusions.invalidSize` 并阻止保存。
- 保存：若 `sameExclusions(form, exclusionsFromLibrary(library.exclusions))` 则直接返回；否则 `updateLibrary(id, { exclusions: exclusionsPatch(form) })`，成功 emit `saved`、toast `saved`，并提示“规则将在下次扫描时生效”（用 `defaultsNote` 之外的 `library.exclusions.saved` 文案包含此句）。
- 只读库不禁用编辑（配置不是媒体写入）；`< 640px` 显示 `mobileHint`。

- [ ] **Step 4: 接入库详情**

`LibraryDetailPage.vue` 的 `tab === "exclusions"` 渲染 `<ExclusionsEditor :library="library" @saved="onLibrarySaved" />`；`onLibrarySaved` 更新 `queryKeys.library(id)` 缓存并 toast 由编辑器负责。

- [ ] **Step 5: 运行测试，确认通过**

Run: `pnpm exec vitest run tests/unit/library-exclusions.spec.ts tests/component/exclusions-editor.spec.ts tests/component/library-detail-page.spec.ts`
Expected: PASS。

- [ ] **Step 6: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/src/lib/library-exclusions.ts \
  frontend/src/components/libraries/ExclusionsEditor.vue \
  frontend/src/pages/LibraryDetailPage.vue \
  frontend/tests/unit/library-exclusions.spec.ts \
  frontend/tests/component/exclusions-editor.spec.ts
git commit -m "feat(frontend): add exclusions editor"
```

---

### Task 7: 命名模板编辑器与本地渲染

**Files:**
- Create: `frontend/src/lib/template-render.ts`
- Create: `frontend/src/components/libraries/TemplateEditor.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`
- Test: `frontend/tests/unit/template-render.spec.ts`
- Test: `frontend/tests/component/template-editor.spec.ts`

**Interfaces:**
- Produces: `TemplateMode = "rename_in_place" | "archive"`、`TemplateContext`、`DEFAULT_TEMPLATES`、`MULTI_EPISODE_TEMPLATES`、`TEMPLATE_VARIABLES`、`chooseTemplate(templates: Record<string, unknown>, mode: TemplateMode, mediaType: MediaType, multiEpisode: boolean): string`、`renderTemplate(template: string, context: TemplateContext): string`、`findUnknownVariables(template: string): string[]`、`truncateUtf8(value: string, maxBytes: number): string`。
- Produces: `TemplateEditor.vue` props `{ library: Library }`，emits `saved: [Library]`。
- Consumes: `updateLibrary`、`useToastStore`、`translateError`。

**必须与后端 `backend/app/domain/services/template_renderer.py` 逐条对齐：**
- 占位符 `/\{([a-z_]+)(?::(\d+))?\}/g`；未知变量渲染为空。
- 非 `ext` 变量中的 `/` 与 `\` 替换为空格；宽度仅在值全为数字时 `padStart(width, "0")`。
- `_cleanup` 的正则顺序：压缩空白 → `\s*-\s*-\s*` → ` - ` → `\s+-\s+(?=\.)` 删除 → 行尾 `-` 删除 → 行首 `-` 删除 → `()` / `[]` 删除 → `\s+\.` → `.` → `\s*/\s*` → `/` → `/{2,}` → `/` → 压缩空白 → 去首尾 ` /`。
- `_sanitize_path`：按 `/` 分段；每段替换 `[\\:*?"<>|]` 为空格；`\s+\.` → `.`；压缩空格；去首尾 ` .`；丢弃空段；每段 `truncateUtf8(segment, 255)`。
- `truncateUtf8` 用 `TextEncoder` / `TextDecoder`，截断后回退到不产生半个 UTF-8 字符。
- 默认模板与多集模板字符串逐字复制自 `backend/app/domain/values/template.py`。
- `TEMPLATE_VARIABLES`：`title`、`original_title`、`year`、`season`、`episode`、`episode_end`、`episode_title`、`quality`、`source`、`group`、`ext`。

- [ ] **Step 1: 写渲染的 10 个样例失败测试**

`frontend/tests/unit/template-render.spec.ts` 的样例（每条断言都要与后端一致）：

```ts
import { describe, expect, it } from "vitest";
import {
  DEFAULT_TEMPLATES,
  MULTI_EPISODE_TEMPLATES,
  chooseTemplate,
  findUnknownVariables,
  renderTemplate,
  truncateUtf8,
} from "@/lib/template-render";

const base = {
  title: "绝命毒师",
  originalTitle: "Breaking Bad",
  year: 2008,
  season: 1,
  episode: 7,
  episodeEnd: null,
  episodeTitle: "试播集",
  quality: "1080p",
  source: "WEB-DL",
  group: "GROUP",
  ext: ".mkv",
};

describe("template renderer parity", () => {
  it("renders the default tv rename template", () => {
    expect(renderTemplate(DEFAULT_TEMPLATES.rename_in_place.tv, base)).toBe(
      "绝命毒师 - S01E07 - 试播集.mkv",
    );
  });

  it("renders the default movie archive template", () => {
    expect(renderTemplate(DEFAULT_TEMPLATES.archive.movie, { ...base, episode: null, episodeTitle: null })).toBe(
      "绝命毒师 (2008)/绝命毒师 (2008).mkv",
    );
  });

  it("collapses empty values and dangling separators", () => {
    expect(
      renderTemplate("{title} - {quality} - {source}{ext}", {
        ...base,
        quality: null,
        source: null,
      }),
    ).toBe("绝命毒师.mkv");
  });

  it("replaces slash and backslash in values", () => {
    expect(renderTemplate("{title}{ext}", { ...base, title: "A/B\\C" })).toBe(
      "A B C.mkv",
    );
  });

  it("replaces illegal filename characters", () => {
    expect(renderTemplate("{title}{ext}", { ...base, title: 'A:B*C?D"E<F>G|H' })).toBe(
      "A B C D E F G H.mkv",
    );
  });

  it("pads numeric placeholders and leaves non-numeric values alone", () => {
    expect(renderTemplate("S{season:02}E{episode:03}", base)).toBe("S01E007");
    expect(renderTemplate("{episode_title:02}", base)).toBe("试播集");
  });

  it("renders multi-episode defaults with episode_end", () => {
    expect(
      renderTemplate(MULTI_EPISODE_TEMPLATES.rename_in_place, {
        ...base,
        episode: 1,
        episodeEnd: 2,
      }),
    ).toBe("绝命毒师 - S01E01-E02 - 试播集.mkv");
  });

  it("truncates each path segment to 255 UTF-8 bytes without breaking a character", () => {
    const long = "剧".repeat(200);
    const result = renderTemplate("{title}{ext}", { ...base, title: long });
    expect(new TextEncoder().encode(result).length).toBeLessThanOrEqual(255);
    expect(result).toBe("剧".repeat(85));
  });

  it("chooses the custom template, then the media default", () => {
    expect(
      chooseTemplate(
        { rename_in_place: { tv: "{title}{ext}" } },
        "rename_in_place",
        "tv",
        false,
      ),
    ).toBe("{title}{ext}");
    expect(chooseTemplate({}, "rename_in_place", "anime", false)).toBe(
      DEFAULT_TEMPLATES.rename_in_place.anime,
    );
    expect(chooseTemplate({}, "archive", "tv", true)).toBe(
      MULTI_EPISODE_TEMPLATES.archive,
    );
  });

  it("finds unknown variables and truncates UTF-8 safely", () => {
    expect(findUnknownVariables("{title}{bogus}{season:02}")).toEqual(["bogus"]);
    expect(truncateUtf8("剧".repeat(100), 4)).toBe("剧");
  });
});
```

`frontend/tests/component/template-editor.spec.ts`：
- 只显示当前库媒体类型；其他类型折叠在“其他媒体类型”下。
- 点击变量 chip 插入到光标处。
- 本地预览显示渲染结果，标“本地模拟”。
- 自定义模板缺少 `{episode_end}` 时显示多集警告。
- 未知变量阻止保存并高亮。
- 原地重命名模板含 `/` 阻止保存。
- 保存只提交 `templates`；成功 toast。
- 只读库仍可编辑保存。
- 375px 显示 `mobileHint`。

- [ ] **Step 2: 运行测试，确认失败**

Run: `pnpm exec vitest run tests/unit/template-render.spec.ts tests/component/template-editor.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现渲染器**

逐条移植 `backend/app/domain/services/template_renderer.py`，函数命名与接口一致。`TemplateContext` 字段用 camelCase（`originalTitle`、`episodeEnd`、`episodeTitle`），`renderTemplate` 内部映射到占位符名。`chooseTemplate` 的 `templates` 形状为 `{ rename_in_place?: Record<string,string>, archive?: Record<string,string> }`。

- [ ] **Step 4: 实现模板编辑器**

`TemplateEditor.vue`：
- 模式标签「原地重命名 / 整理归档」（`SegmentedControl`，`name="template-mode"`）。
- 媒体类型：当前库类型为主槽位；其他两个类型放在 `<details>`「其他媒体类型」中。
- 每个模式 × 类型保存一个模板字符串；初始值来自 `library.templates`，缺失时用 `chooseTemplate(...)` 的默认值。
- 输入框（`<textarea data-testid="template-input-<mode>-<type>">`）+ 变量 chips（`data-testid="template-var-<name>"`）；插入到 `selectionStart`。
- 预览：用 `renderTemplate` + 固定样例上下文（`title: "示例剧集"`、`year: 2024`、`season: 1`、`episode: 3`、`episodeEnd: 5`、`episodeTitle: "示例标题"`、`quality: "1080p"`、`source: "WEB-DL"`、`group: "GROUP"`、`ext: ".mkv"`），显示 `library.templates.previewLabel`（本地模拟）。
- 校验：未知变量 → `library.templates.invalidUnknown`；渲染为空 → `invalidEmpty`；`mode === "rename_in_place"` 且模板含 `/` → `invalidSlash`。错误显示在输入框下方并阻止保存。
- 警告：`episodeEnd > episode` 且模板不含 `{episode_end` → `warningMulti`；未知变量 → `warningUnknown`；渲染空 → `warningEmpty`；原地模式含 `/` → `warningSlash`。
- 保存：只提交 `{ templates: { [mode]: { [mediaType]: template } } }` 中与原始不同的模式 / 类型；合并到现有 `library.templates`；成功后 emit `saved`、toast `saved`。
- 只读库不禁用；`< 640px` 显示 `mobileHint`。

- [ ] **Step 5: 接入库详情**

`tab === "templates"` 渲染 `<TemplateEditor :library="library" @saved="onLibrarySaved" />`。

- [ ] **Step 6: 运行测试，确认通过**

Run: `pnpm exec vitest run tests/unit/template-render.spec.ts tests/component/template-editor.spec.ts tests/component/library-detail-page.spec.ts`
Expected: PASS。

- [ ] **Step 7: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/src/lib/template-render.ts \
  frontend/src/components/libraries/TemplateEditor.vue \
  frontend/src/pages/LibraryDetailPage.vue \
  frontend/tests/unit/template-render.spec.ts \
  frontend/tests/component/template-editor.spec.ts
git commit -m "feat(frontend): add template editor with local preview"
```

---

### Task 8: 命令面板与快捷键说明

**Files:**
- Create: `frontend/src/lib/commands.ts`
- Create: `frontend/src/components/shell/CommandPalette.vue`
- Create: `frontend/src/components/shell/ShortcutsDialog.vue`
- Modify: `frontend/src/components/shell/AppShell.vue`
- Modify: `frontend/src/components/shell/TopStrip.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`（`?scan=new` / `?plan=new`）
- Modify: `frontend/src/pages/ReviewPage.vue`（`?auto_match=1`）
- Test: `frontend/tests/unit/commands.spec.ts`
- Test: `frontend/tests/component/command-palette.spec.ts`
- Test: `frontend/tests/component/shortcuts-dialog.spec.ts`
- Test: `frontend/tests/component/app-shell.spec.ts`（扩展）

**Interfaces:**
- Produces: `CommandGroup = "go" | "libraries" | "actions"`、`CommandItem = { id: string; label: string; group: CommandGroup; hint?: string; keywords?: string[]; run: () => void | Promise<void> }`、`filterCommands(items: CommandItem[], query: string): CommandItem[]`、`commandGroupLabelKey(group: CommandGroup): string`。
- Produces: `CommandPalette.vue` props `{ open: boolean }`，emits `update:open: [boolean]`。
- Produces: `ShortcutsDialog.vue` props `{ open: boolean }`，emits `update:open: [boolean]`。
- Produces: `TopStrip.vue` emits `openCommand: []`。
- Consumes: `useRouter`、`useRoute`、`useQuery(listLibraries)`、`useUiStore`、`libraries` 数据。

**命令面板行为（精确）：**
- 全局快捷键：`(event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k"` 切换；`event.key === "?"` 且焦点不在输入 / textarea / select / contenteditable 时打开快捷键说明；`Escape` 关闭。
- 输入框自动聚焦；`ArrowDown` / `ArrowUp` 移动高亮；`Enter` 执行；`Escape` 关闭；点击执行。
- 分组顺序 go → libraries → actions；`filterCommands` 对 label / hint / keywords 做不区分大小写的包含匹配。
- go 组：仪表盘 `/`、审核 `/review`、执行计划 `/plans`、任务中心 `/tasks`、媒体库 `/libraries`、媒体源端点 `/sources`、设置 `/settings`。
- libraries 组：每个媒体库一项，label 为库名，hint 为媒体类型，执行后跳 `/libraries/:id`。
- actions 组：仅当当前路由有 `params.id`（`libraryDetail` 或 `review`）时出现，且只包含：开始扫描（跳 `/libraries/:id?scan=new`）、自动匹配（跳 `/libraries/:id/review?auto_match=1`）、生成计划（跳 `/libraries/:id?plan=new`）。没有媒体库上下文时不显示该组。
- 只读库不显示任何“执行”动作（本阶段没有执行命令，测试断言 actions 组不含执行）。

- [ ] **Step 1: 写命令过滤与面板的失败测试**

`frontend/tests/unit/commands.spec.ts`：

```ts
import { describe, expect, it, vi } from "vitest";
import { filterCommands, type CommandItem } from "@/lib/commands";

const items: CommandItem[] = [
  { id: "go-settings", label: "设置", group: "go", keywords: ["settings"], run: vi.fn() },
  { id: "lib-1", label: "剧集库", group: "libraries", hint: "电视剧", run: vi.fn() },
  { id: "scan", label: "开始扫描", group: "actions", run: vi.fn() },
];

describe("filterCommands", () => {
  it("returns everything for an empty query", () => {
    expect(filterCommands(items, "  ")).toEqual(items);
  });

  it("matches label, hint and keywords case-insensitively", () => {
    expect(filterCommands(items, "SETTING").map((item) => item.id)).toEqual(["go-settings"]);
    expect(filterCommands(items, "电视剧").map((item) => item.id)).toEqual(["lib-1"]);
    expect(filterCommands(items, "扫描").map((item) => item.id)).toEqual(["scan"]);
  });

  it("returns an empty list when nothing matches", () => {
    expect(filterCommands(items, "不存在")).toEqual([]);
  });
});
```

`frontend/tests/component/command-palette.spec.ts`：
- 打开时输入框聚焦，列出 go 组与媒体库组。
- 输入“设置”后只剩设置项，Enter 触发 router.push `/settings`。
- 当前路由为 `/libraries/7` 时出现 actions 组；`/` 时不出现。
- 无结果时显示 `command.empty`。
- Esc 关闭并 emit `update:open(false)`。
- 方向键改变高亮，Enter 执行高亮项。

`frontend/tests/component/shortcuts-dialog.spec.ts`：打开时列出全局与审核快捷键；Esc 关闭；`?` 打开（在 AppShell 测试中）。

`frontend/tests/component/app-shell.spec.ts` 扩展：`Ctrl+K` 打开命令面板；输入框聚焦时 `?` 不打开快捷键说明；`?` 在非输入态打开；Esc 关闭。

- [ ] **Step 2: 运行测试，确认失败**

Run: `pnpm exec vitest run tests/unit/commands.spec.ts tests/component/command-palette.spec.ts tests/component/shortcuts-dialog.spec.ts tests/component/app-shell.spec.ts`
Expected: FAIL。

- [ ] **Step 3: 实现命令过滤、面板与快捷键说明**

`lib/commands.ts` 按接口实现。

`CommandPalette.vue`：
- Reka `DialogRoot` / `DialogPortal` / `DialogOverlay` / `DialogContent`；`DialogTitle` 用 `command.title`；`DialogDescription` 用 `command.description`。
- 内容：搜索输入 `command-input`、`role="listbox"` 的列表、每组一个 `role="group"` + 组标题、每个选项 `role="option"` + `:aria-selected`；激活项滚动到可见。
- 空状态 `command.empty`。
- 使用 `queryKeys.libraries` 的 `useQuery`；媒体库加载失败时 libraries 组不渲染（不阻塞其他命令）。
- 触发执行后 `emit("update:open", false)`。

`ShortcutsDialog.vue`：Reka `DialogRoot`；表格列出 `shortcuts.openPalette`（⌘K / Ctrl+K）、`focusSearch`（/）、`queueNext`（J）、`queuePrev`（K）、`openItem`（Enter）、`lock`（L）、`scrape`（S）、`close`（Esc）、`help`（?）；分组 global / review。

- [ ] **Step 4: 接入 AppShell 与 TopStrip**

`AppShell.vue`：
- 维护 `commandOpen`、`shortcutsOpen`。
- `onMounted` 绑定 `window` keydown，`onBeforeUnmount` 解绑；忽略 `isEditableTarget(event.target)`（复用 `@/lib/review` 的 `isEditableTarget`）。
- `<TopStrip @open-command="commandOpen = true" />`；`<CommandPalette v-model:open="commandOpen" />`；`<ShortcutsDialog v-model:open="shortcutsOpen" />`。
- 测试环境中 `window` 可用。

`TopStrip.vue`：
- 在活动胶囊左侧加按钮 `data-testid="command-trigger"`，`aria-label="command.trigger"`，显示搜索图标 + `<kbd>⌘K</kbd>`；emit `openCommand`。
- 640px 以下只显示图标，隐藏 kbd 文本。

- [ ] **Step 5: 接入查询意图**

`LibraryDetailPage.vue`：在现有 `watch(route.query.plan === "new")` 旁增加：
```ts
watch(
  () => route.query.scan,
  (value) => {
    if (value !== "new") return;
    scanOpen.value = true;
    const query = { ...route.query };
    delete query.scan;
    void router.replace({ query });
  },
  { immediate: true },
);
```
扫描弹窗打开后与现有 `plan` 行为一致。

`ReviewPage.vue`：增加 `watch(() => route.query.auto_match, ...)`，值为 `"1"` 时 `autoMatchOpen.value = true` 并删除该 query；`immediate: true`。

- [ ] **Step 6: 运行测试，确认通过**

Run: `pnpm exec vitest run tests/unit/commands.spec.ts tests/component/command-palette.spec.ts tests/component/shortcuts-dialog.spec.ts tests/component/app-shell.spec.ts tests/component/library-detail-page.spec.ts tests/component/review-page.spec.ts`
Expected: PASS。

- [ ] **Step 7: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/src/lib/commands.ts frontend/src/components/shell/CommandPalette.vue \
  frontend/src/components/shell/ShortcutsDialog.vue frontend/src/components/shell/AppShell.vue \
  frontend/src/components/shell/TopStrip.vue frontend/src/pages/LibraryDetailPage.vue \
  frontend/src/pages/ReviewPage.vue \
  frontend/tests/unit/commands.spec.ts frontend/tests/component/command-palette.spec.ts \
  frontend/tests/component/shortcuts-dialog.spec.ts frontend/tests/component/app-shell.spec.ts \
  frontend/tests/component/library-detail-page.spec.ts frontend/tests/component/review-page.spec.ts
git commit -m "feat(frontend): add command palette and shortcuts help"
```

---

### Task 9: 移动端底部工作栏与表格卡片化

**Files:**
- Create: `frontend/src/components/shell/MobileTabBar.vue`
- Modify: `frontend/src/components/shell/AppShell.vue`
- Modify: `frontend/src/components/shell/SidebarNav.vue`（移除 / 保留媒体查询，确保 640px 以下隐藏）
- Modify: `frontend/src/styles/base.css`（`.data-table--cards` 与移动端触控目标）
- Modify: `frontend/src/pages/SourcesPage.vue`
- Modify: `frontend/src/pages/LibrariesPage.vue`
- Modify: `frontend/src/pages/TasksPage.vue`
- Modify: `frontend/src/pages/PlansPage.vue`
- Modify: `frontend/src/components/plans/PlanLedger.vue`
- Modify: `frontend/src/pages/LibraryDetailPage.vue`（概览两个表格）
- Modify: `frontend/src/components/media/SeriesTable.vue`（改用共享卡片规则）
- Test: `frontend/tests/component/mobile-tab-bar.spec.ts`
- Test: `frontend/tests/component/app-shell.spec.ts`（扩展）
- Test: `frontend/tests/e2e/assets.spec.ts`（375px 断言）

**Interfaces:**
- Produces: `MobileTabBar.vue` 无 props；内部使用 `useRoute`、`useRouter`、`useSessionStore`、`useToastStore`。
- 四个主项：`review`（`/review`，图标 `ClipboardCheck`）、`plans`（`/plans`，`ClipboardList`）、`tasks`（`/tasks`，`ListTodo`）、`more`（按钮）。
- “更多”抽屉：`Drawer placement="bottom"`，链接 仪表盘 `/`、媒体库 `/libraries`、媒体源端点 `/sources`、设置 `/settings`；登出按钮（非 `authDisabled`）；关闭按钮。
- 触控目标 ≥ 44px；`aria-current="page"` 用于当前项；“更多”按钮 `aria-expanded`。

- [ ] **Step 1: 写底部栏的失败测试**

`frontend/tests/component/mobile-tab-bar.spec.ts`：
- 渲染 4 个按钮 / 链接，文本为审核 / 计划 / 任务 / 更多。
- 当前路由为 `/plans` 时计划项有 `aria-current="page"`。
- 点击“更多”打开抽屉，包含仪表盘 / 媒体库 / 媒体源端点 / 设置链接。
- 点击“设置”后 router 跳到 `/settings`。
- `authDisabled` 时抽屉不显示登出。

`frontend/tests/component/app-shell.spec.ts` 扩展：渲染 `MobileTabBar`（`data-testid="mobile-tab-bar"`）；在 640px 以下仍渲染 SidebarNav（由 CSS 隐藏），但底部栏存在。

- [ ] **Step 2: 运行测试，确认失败**

Run: `pnpm exec vitest run tests/component/mobile-tab-bar.spec.ts tests/component/app-shell.spec.ts`
Expected: FAIL，报找不到 `MobileTabBar.vue`。

- [ ] **Step 3: 实现底部栏与外壳布局**

`MobileTabBar.vue`：
- `<nav class="mobile-tab-bar" data-testid="mobile-tab-bar" :aria-label="t('mobile.menu')">`，`position: fixed; inset: auto 0 0 0; z-index: 15; display: none;`；`@media (max-width: 639px) { display: grid; grid-template-columns: repeat(4, 1fr); }`。
- 每项最小高度 56px，含图标 + 文字；更多按钮打开 `Drawer`（`placement="bottom"`，标题 `mobile.more`）。
- 更多抽屉内容用 `<nav>` + `RouterLink` 列表；登出调用 `session.logout()` 后 `router.push({ name: "login" })`。

`AppShell.vue`：
- 在 `</div>` 前渲染 `<MobileTabBar />`。
- `<640px` 时 `.app-shell` 保持 flex 列；`.app-shell__main` 已有 `padding-bottom: 72px`，改为 `padding-bottom: 88px` 以容纳底栏。
- SidebarNav 的 `.sidebar` 在 `<640px` 由 AppShell 媒体查询或 SidebarNav 自身 `display: none`；保留桌面 / 平板行为。

`SidebarNav.vue`：删除 `<640px` 的 `position: fixed; inset: auto 0 0 0` 规则，改为 `display: none`；其余不变。

- [ ] **Step 4: 实现共享表格卡片规则并应用**

`frontend/src/styles/base.css` 追加：

```css
@media (max-width: 639px) {
  .data-table--cards thead {
    display: none;
  }

  .data-table--cards tbody tr {
    display: grid;
    gap: var(--space-1);
    padding: var(--space-3) 0;
    border-bottom: 1px solid var(--line);
  }

  .data-table--cards td {
    display: grid;
    grid-template-columns: 96px minmax(0, 1fr);
    gap: var(--space-2);
    min-height: 44px;
    padding: 0;
    border: 0;
    align-items: center;
  }

  .data-table--cards td::before {
    content: attr(data-label);
    color: var(--text-muted);
    font-size: var(--text-xs);
  }

  .data-table--cards td[data-label=""]::before {
    content: none;
  }

  .app-button {
    min-height: 44px;
  }
}
```

给以下表格加 `class="data-table data-table--cards"`，并给每个 `<td>` 加 `:data-label`（操作列用“操作”，无标题单元格用空字符串）：
- `pages/SourcesPage.vue`、`pages/LibrariesPage.vue`、`pages/TasksPage.vue`、`pages/PlansPage.vue`
- `components/plans/PlanLedger.vue`：给 `plan-ledger__table` 追加 `data-table--cards` 类，并为每个 `<td>` 补 `:data-label`；保留现有的桌面两列账本样式。
- `pages/LibraryDetailPage.vue` 概览的最近任务 / 最近计划两个表格

`SeriesTable.vue` 删除自定义移动端 block 样式，改用 `.data-table--cards`（保留筛选与分页的移动端布局）；确保 375px 下 `thead` 隐藏、每行纵向排列、无横向溢出。

- [ ] **Step 5: 更新 E2E 375px 断言**

在 `assets.spec.ts` 第 11–13 段增加：
- 每个 375px 页面断言 `page.getByTestId("mobile-tab-bar")` 可见。
- 点击“更多”后抽屉包含“设置”；关闭抽屉。
- 对 `/sources`、`/libraries`、`/tasks`、`/plans`、计划详情、库详情剧集标签断言 `page.locator(".data-table--cards thead").first()` 不可见（`toBeHidden()`），且 `document.documentElement.scrollWidth <= clientWidth` 仍为 true。
- 断言媒体源行内“编辑”按钮高度 ≥ 44px（`boundingBox().height`）。

- [ ] **Step 6: 运行测试，确认通过**

Run: `pnpm exec vitest run tests/component/mobile-tab-bar.spec.ts tests/component/app-shell.spec.ts tests/component/series-table.spec.ts tests/component/plan-ledger.spec.ts`
Expected: PASS。

- [ ] **Step 7: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/src/components/shell/MobileTabBar.vue frontend/src/components/shell/AppShell.vue \
  frontend/src/components/shell/SidebarNav.vue frontend/src/styles/base.css \
  frontend/src/pages/SourcesPage.vue frontend/src/pages/LibrariesPage.vue \
  frontend/src/pages/TasksPage.vue frontend/src/pages/PlansPage.vue \
  frontend/src/components/plans/PlanLedger.vue frontend/src/pages/LibraryDetailPage.vue \
  frontend/src/components/media/SeriesTable.vue \
  frontend/tests/component/mobile-tab-bar.spec.ts frontend/tests/component/app-shell.spec.ts \
  frontend/tests/e2e/assets.spec.ts
git commit -m "feat(frontend): add mobile tab bar and card tables"
```

---

### Task 10: axe 可访问性扫描与修复

**Files:**
- Modify: `frontend/package.json`（新增 `@axe-core/playwright@4.14.1` devDependency）
- Create: `frontend/tests/e2e/a11y.ts`
- Modify: `frontend/tests/e2e/assets.spec.ts`
- Modify: `frontend/src/styles/base.css`（仅在 axe 输出要求时）
- Modify: 违规页面 / 组件（按 axe 输出）

**Interfaces:**
- Produces: `expectNoSeriousViolations(page: Page, name: string): Promise<void>`，使用 `@axe-core/playwright` 的 `AxeBuilder` 扫描 `wcag2a` / `wcag2aa`，失败时把 `violations` 的 `id`、`impact`、`nodes.target` 拼进断言消息。
- 扫描点：初始化页、登录页、仪表盘、媒体库列表、媒体库详情概览、剧集标签、排除规则标签、命名模板标签、审核工作台、计划列表、计划详情、任务中心、设置页。
- 只拦截 `serious` / `critical`；`moderate` / `minor` 记录为 lint 输出但不失败。

- [ ] **Step 1: 安装并写 axe 辅助**

Run: `cd frontend && pnpm add -D @axe-core/playwright@4.14.1`
Expected: `package.json` 与 `pnpm-lock.yaml` 更新。

`frontend/tests/e2e/a11y.ts`：

```ts
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

export async function expectNoSeriousViolations(page: Page, name: string): Promise<void> {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa"])
    .analyze();
  const blocking = results.violations.filter(
    (violation) => violation.impact === "serious" || violation.impact === "critical",
  );
  expect(
    blocking.map((violation) => `${violation.id}: ${violation.nodes.map((node) => node.target.join(" ")).join(", ")}`),
    `${name} axe serious/critical`,
  ).toEqual([]);
}
```

- [ ] **Step 2: 在 E2E 流程中加入扫描，运行并记录违规**

在 `assets.spec.ts` 的关键节点调用 `await expectNoSeriousViolations(page, "…")`：初始化页、仪表盘、媒体库详情（概览 / 剧集 / 排除规则 / 模板）、审核、计划列表 / 详情、任务、设置，以及结束前登出后的登录页。

Run: `pnpm e2e --grep "asset flow"`
Expected: FAIL，输出具体 axe 违规（serious / critical）。

- [ ] **Step 3: 逐项修复 ax 违规**

按输出修复，不关闭规则、不加 `disableRules`。常见落点与修复方向（以实际输出为准）：
- 颜色对比：调整 `tokens.css` 的 `--text-faint` / `--text-muted` 或使用处的前景，使正文 ≥ 4.5:1、大文本 ≥ 3:1；状态不能只靠颜色。
- 表单：每个输入有 `<label>` 或 `aria-label`；错误用 `aria-describedby`。
- 表格：`<th scope="col">`；空表格不渲染表头。
- 标题层级：页面一个 `h1`，分区 `h2`，不跳级。
- 对话框：Reka 已提供 `DialogTitle` / `Description`；检查命令面板、快捷键、地图抽屉。
- 图标按钮：有 `aria-label`；装饰图标 `aria-hidden="true"`。
- 底部工作栏：`aria-current`、可访问名称。

每修一类，重新运行同一条 E2E 直到 axe 输出为空。

- [ ] **Step 4: 验证 axe 通过**

Run: `pnpm e2e --grep "asset flow"`
Expected: PASS，axe 无 serious / critical。

- [ ] **Step 5: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/package.json frontend/pnpm-lock.yaml frontend/tests/e2e/a11y.ts \
  frontend/tests/e2e/assets.spec.ts frontend/src
git commit -m "test(frontend): enforce axe accessibility checks"
```

---

### Task 11: 视觉基线与空 / 错 / 载入状态

**Files:**
- Modify: `frontend/tests/e2e/assets.spec.ts`
- Create: `frontend/tests/e2e/screenshots/`（基线 PNG）
- Modify: 缺失空 / 错 / 载入状态的页面（按审计结果）
- Modify: `frontend/src/styles/base.css`（如需固定字体渲染 / reduced motion）

**Interfaces:**
- 截图点：
  1. 审核工作台：锁定筛选、桌面 1440×900，截 `review.png`。
  2. 计划账本：执行完成后、撤销前，截 `plan-ledger.png`。
  3. 登录页：流程结束后登出，截 `login.png`。
- 截图选项：先 `await page.setViewportSize({ width: 1440, height: 900 })`（登录页截图在移动端断言之后执行，必须先恢复视口）；`animations: "disabled"`、`caret: "hide"`、`maxDiffPixelRatio: 0.01`；mask `.relative-time`、`[data-testid="activity-pill"]`、`.toast-host`。
- 截图时机：审核工作台与计划账本在移动端断言之前截取；登录页在流程最后登出后截取。
- 先运行 `pnpm e2e --grep "asset flow" --update-snapshots` 生成基线，再正常运行一次确认通过。

**空 / 错 / 载入审计清单（逐项确认，缺则补）：**
- 设置页：加载骨架 / `ErrorState` + 重试；缓存清理 pending / 错误；秘密字段保存错误。
- 剧集标签：加载 / 错误 / 空（无剧集 / 筛选无结果）。
- 排除规则 / 模板：保存错误；只读提示；移动端建议。
- 命令面板：无结果；媒体库加载失败不阻塞。
- 计划标签：加载 / 错误 / 空 / 超过 100 条提示。
- 危险区：运行中任务禁用说明；删除错误。
- 移动端底栏：更多抽屉空用户态。

- [ ] **Step 1: 加入截图断言并生成基线**

在 `assets.spec.ts` 的审核、计划、结束处加入：

```ts
await expect(page).toHaveScreenshot("review.png", {
  animations: "disabled",
  caret: "hide",
  maxDiffPixelRatio: 0.01,
  mask: [
    page.locator(".relative-time"),
    page.getByTestId("activity-pill"),
    page.locator(".toast-host"),
  ],
});
```

Run: `pnpm e2e --grep "asset flow" --update-snapshots`
Expected: PASS，生成 `tests/e2e/screenshots/*.png`。

- [ ] **Step 2: 正常运行确认基线稳定**

Run: `pnpm e2e --grep "asset flow"`
Expected: PASS（截图无差异）。若失败，检查动态内容并按需加入 mask，不要提高 `maxDiffPixelRatio` 超过 0.01。

- [ ] **Step 3: 审计并补齐空 / 错 / 载入状态**

按上面的清单逐项运行对应组件测试；缺失的状态在所属组件补 `loading` / `ErrorState` / `EmptyState`，并为每个新增状态加一条组件测试。不要引入新的视觉语言。

- [ ] **Step 4: 运行全量组件测试**

Run: `pnpm test`
Expected: PASS。

- [ ] **Step 5: 类型检查并提交**

Run: `pnpm typecheck`
Expected: PASS。

```bash
git add frontend/tests/e2e/assets.spec.ts frontend/tests/e2e/screenshots frontend/src
git commit -m "test(frontend): add visual baselines and state coverage"
```

---

### Task 12: 质量门禁、chunk 预算与文档

**Files:**
- Modify: `frontend/scripts/check-bundle-budget.mjs`
- Modify: `README.md`
- Modify: `docs/frontend-design.md`
- Test / gate: 全部命令

**Interfaces:**
- `check-bundle-budget.mjs` 在入口预算之外，读取 manifest 中 `src/pages/ReviewPage.vue` 与 `src/pages/PlanDetailPage.vue` 对应 chunk（`isDynamicEntry`），各自 gzip 后断言 < 80KB；缺失时以错误退出。
- 输出格式：`Review chunk gzip: X KB / 80 KB`、`Plan detail chunk gzip: X KB / 80 KB`。

- [ ] **Step 1: 扩展 bundle 脚本**

在现有入口预算逻辑后追加：

```js
const routeBudgets = [
  ["src/pages/ReviewPage.vue", 80 * 1024, "Review"],
  ["src/pages/PlanDetailPage.vue", 80 * 1024, "Plan detail"],
];
for (const [key, budget, label] of routeBudgets) {
  const chunk = manifest[key];
  if (!chunk) {
    console.error(`Missing manifest entry: ${key}`);
    process.exit(1);
  }
  const bytes = gzipSync(readFileSync(resolve(dist, chunk.file))).length;
  console.log(`${label} chunk gzip: ${(bytes / 1024).toFixed(1)} KB / ${(budget / 1024).toFixed(0)} KB`);
  if (bytes > budget) {
    console.error(`${label} chunk budget exceeded`);
    process.exit(1);
  }
}
```

- [ ] **Step 2: 运行构建与预算**

Run: `pnpm build && pnpm check:bundle`
Expected: PASS，入口 < 250KB，Review / Plan detail 各 < 80KB。

- [ ] **Step 3: 运行全部质量门禁**

Run:
```bash
pnpm typecheck
pnpm lint
pnpm format:check
pnpm test:coverage
pnpm check:openapi
pnpm e2e
```
Expected: 全部 PASS。`test:coverage` 达到行 / 函数 / 语句 ≥ 80%、分支 ≥ 70%；`check:openapi` 无 diff（本阶段不改后端）。

- [ ] **Step 4: 更新文档**

`README.md`：
- 标题改为「前端（阶段 5）」。
- 增加设置页、库详情标签页、剧集标签、排除规则 / 命名模板编辑、命令面板、移动端底栏、axe / 视觉基线的说明。
- 质量门禁命令保持；补充 `pnpm exec playwright test --grep "asset flow"` 与截图基线说明。
- 把「后续阶段」改为「阶段 5 完成，前端阶段 0–5 收官」。

`docs/frontend-design.md` §12.1：
- 在已实现列表中加入「阶段 5 前端：设置页、库详情六标签、命令面板、移动底栏、axe 与视觉基线」。
- 不修改设计愿景本身。

- [ ] **Step 5: 提交**

```bash
git add frontend/scripts/check-bundle-budget.mjs README.md docs/frontend-design.md
git commit -m "docs(frontend): close out stage 5"
```

---

## 自检

- **Spec 覆盖**：设置页 §5.11（账户 / 元数据源 / 代理 / 缓存 / 外观 / 系统 / 关于）、库详情 §5.6（概览 / 剧集 / 排除规则 / 命名模板 / 计划 / 危险区）、命令面板 §8.4、响应式 §9.1、a11y §9.2、测试 §10.4、门禁 §10.5、性能 §10.7、实施顺序 §11 第 5 阶段，逐项有对应任务。
- **接口一致性**：`SettingsDraft`、`diffSettings`、`LibrarySeriesFilters`、`ExclusionsForm`、`TemplateContext`、`CommandItem` 的命名在各任务间一致。
- **Review Focus 覆盖**：秘密字段（Task 3）、模板漂移（Task 7）、URL 组合（Task 5）、只读误禁用（Task 4/6/7）、命令可用性（Task 8）、axe / 截图（Task 10/11）均有测试。
- **不新增后端**：所有数据来自现有接口；`check:openapi` 预期无 diff。
