# 顶部导航重排 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把「媒体库」放到中间导航「任务中心」右侧，把「媒体源端点」放到最右侧操作区，并移除「资产」下拉。

**Architecture:** `navigation.ts` 拆分渲染用 `primaryNav` 与面包屑用 `navSections`；`TopNav.vue` 渲染 5 个主导航项，并在右侧操作区加入 `sourcesNav` 链接。

**Tech Stack:** Vue 3 + TypeScript + Vitest。

**Spec:** [`docs/superpowers/specs/2026-12-02-top-nav-reorg-design.md`](../specs/2026-12-02-top-nav-reorg-design.md)

## Global Constraints

- 不改变路由、页面、API、移动端底部导航与命令面板条目。
- 面包屑分组保持 `资产 › 媒体库` / `资产 › 媒体源端点`。
- 文案走 i18n；不新增文案 key。
- 测试命令：`cd frontend && pnpm test tests/component/top-nav.spec.ts`。

## Review Focus

1. 「媒体库」出现在中间 `<nav>` 内，而不是右侧操作区。
2. 「媒体源端点」出现在 `.navbar-end` 内，窄屏只显示图标且带 `aria-label`。
3. 「资产 ▾」下拉不再渲染。
4. 当前路由为 `/libraries` 或 `/sources` 时对应链接高亮。
5. 面包屑仍能找到 media 项的 `资产` 分组。

---

### Task 1: 重排 TopNav 与导航定义

**Files:**
- Modify: `frontend/src/navigation.ts`
- Modify: `frontend/src/components/shell/TopNav.vue`
- Test: `frontend/tests/component/top-nav.spec.ts`

**Interfaces:**
- Produces:
  - `primaryNav: NavItem[]` = dashboard、review、plans、tasks、libraries。
  - `sourcesNav: NavItem`（即现有 sources 条目）。
  - `navSections` 仍使用 `workNav`（不含 libraries）、`assetNav`（libraries、sources）、`systemNav`，供面包屑使用。

- [ ] **Step 1: 写失败的 TopNav 测试**

在 `top-nav.spec.ts` 的现有测试中增加：

```ts
const centerNav = wrapper.get("nav[aria-label]");
expect(centerNav.find('[data-testid="nav-libraries"]').exists()).toBe(true);
expect(wrapper.get('.navbar-end [data-testid="nav-sources"]').exists()).toBe(true);
expect(wrapper.text()).not.toContain("资产");
```

再补一个当前路由高亮测试：

```ts
it("highlights the libraries nav item on the libraries route", async () => {
  const { wrapper, router } = await mountNav();
  await router.push("/libraries");
  await flushPromises();
  expect(
    wrapper.get('[data-testid="nav-libraries"]').attributes("aria-current"),
  ).toBe("page");
});
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && pnpm test tests/component/top-nav.spec.ts`
Expected: FAIL，媒体库当前在「资产」下拉内、媒体源端点不在 `.navbar-end`、页面仍含「资产」。

- [ ] **Step 3: 修改 `navigation.ts`**

- 保留 `libraries`、`sources` 条目。
- 新增 `workNav = [dashboard, review, plans, tasks]`。
- `export const primaryNav: NavItem[] = [...workNav, libraries]`。
- `export const sourcesNav: NavItem = sources`。
- `navSections` 改为使用 `workNav`、`assetNav`、`systemNav`。
- 保持 `assetNav = [libraries, sources]` 供面包屑。

- [ ] **Step 4: 修改 `TopNav.vue`**

- 删除 `ChevronDown` 导入与整个 `<details class="dropdown">` 块。
- 从 `@/navigation` 导入 `sourcesNav`，不再导入 `assetNav`。
- 在 `.navbar-end` 中，命令按钮之后、`<ScanAction />` 之前加入：

```vue
<RouterLink
  :to="sourcesNav.path"
  data-testid="nav-sources"
  :aria-label="t(sourcesNav.labelKey)"
  :aria-current="isActive(sourcesNav) ? 'page' : undefined"
  class="btn btn-ghost btn-sm gap-2"
  :class="{ 'btn-active': isActive(sourcesNav) }"
>
  <component :is="sourcesNav.icon" :size="16" aria-hidden="true" />
  <span class="hidden xl:inline">{{ t(sourcesNav.labelKey) }}</span>
</RouterLink>
```

- 中间导航的 `v-for="item in primaryNav"` 不变，因此 libraries 自动出现在 tasks 之后。

- [ ] **Step 5: 运行测试与检查**

Run:
```bash
cd frontend && pnpm test tests/component/top-nav.spec.ts
cd frontend && pnpm typecheck
cd frontend && pnpm lint
```
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/navigation.ts frontend/src/components/shell/TopNav.vue \
  frontend/tests/component/top-nav.spec.ts
git commit -m "feat(frontend): reorganize top navigation"
```

---

## Self-Review Notes

- **Spec coverage:** 媒体库移入主导航（Task 1）、媒体源端点移入右侧操作区（Task 1）、移除资产下拉（Task 1）、面包屑分组保留（navigation.ts）、测试（Task 1）。
- **Review Focus tests:** 中间 nav/右侧 nav 归属、资产下拉消失、路由高亮；窄屏图标由 `hidden xl:inline` 保证。
- **Type consistency:** `sourcesNav` 为完整 `NavItem`，与 `isActive` 和 `RouterLink` 绑定一致。
