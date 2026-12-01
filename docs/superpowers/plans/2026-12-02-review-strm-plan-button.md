# 审核工作台 STRM 计划按钮 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在审核工作台“已选剧集操作”栏新增「为符合条件的剧集生成STRM计划」按钮，使用选中且可进入计划的剧集创建 STRM 计划。

**Architecture:** `ReviewSelectionStrip` 新增按钮与 `generateStrmPlan` 事件；`ReviewPage` 只使用下方多选框的选中集合（`selectedSeriesById` → `matched`/`locked` → `selectedPlanSeriesIds`），调用已有 `createStrmPlan(libraryId, selectedPlanSeriesIds)`，复用 `usePlanGeneration` 进入计划详情。不使用库内全部剧集。无需改后端。

**Tech Stack:** Vue 3、TypeScript、Vitest、现有 `@/api/libraries` 与 `usePlanGeneration`。

**Spec:** [`docs/superpowers/specs/2026-12-02-review-strm-plan-button-design.md`](../specs/2026-12-02-review-strm-plan-button-design.md)

## Global Constraints

- 前端文案全部走 i18n，默认 `zh-CN`。
- 不修改后端 API、数据库或 STRM 计划模型。
- 计划生成只读；真正写入仍在计划详情的“确认 → 执行”闸门。
- 按钮只在有可进入计划的选中剧集、媒体库已配置 STRM 镜像、且媒体库不是电影类型时启用。
- 测试命令：`cd frontend && pnpm test tests/component/review-selection-strip.spec.ts tests/component/review-page.spec.ts`。

## Review Focus

1. 选中列表只含未匹配/低置信度时，按钮禁用（`planEligibleCount === 0`）。
2. 媒体库未配置 `strm` 时，按钮禁用并显示配置提示。
3. 电影库时，按钮禁用并显示不支持提示。
4. 选中混合 eligible 与低置信度时，只把 eligible 的 series IDs 传给 `createStrmPlan`。
5. `createStrmPlan` 调用失败时，通过现有 toast 显示错误，不导航。

---

### Task 1: ReviewSelectionStrip 新增 STRM 按钮

**Files:**
- Modify: `frontend/src/components/media/ReviewSelectionStrip.vue`
- Modify: `frontend/src/i18n/zh-CN.json`
- Test: `frontend/tests/component/review-selection-strip.spec.ts`

**Interfaces:**
- Consumes: 现有 `planEligibleCount`、`t()`。
- Produces:
  - Props 新增 `strmPlanDisabled?: boolean`（默认 `false`）、`strmPlanTitle?: string`。
  - Emit 新增 `generateStrmPlan: []`。
  - 按钮 `data-testid="selection-generate-strm-plan"`，label key `review.strmPlanGenerateSelected`。

- [ ] **Step 1: 写失败的组件测试**

在 `review-selection-strip.spec.ts` 增加：

```ts
it("emits generateStrmPlan when the strm button is clicked", async () => {
  const wrapper = mount(ReviewSelectionStrip, {
    props: {
      items: [],
      selectedCount: 2,
      planEligibleCount: 1,
      running: false,
      batchDisabled: false,
    },
    global: { plugins: [i18n] },
  });

  expect(wrapper.text()).toContain("为符合条件的剧集生成STRM计划");
  await wrapper.get("[data-testid='selection-generate-strm-plan']").trigger("click");
  expect(wrapper.emitted("generateStrmPlan")).toHaveLength(1);
});

it("disables strm plan when disabled and shows the reason", () => {
  const wrapper = mount(ReviewSelectionStrip, {
    props: {
      items: [],
      selectedCount: 1,
      planEligibleCount: 1,
      running: false,
      batchDisabled: false,
      strmPlanDisabled: true,
      strmPlanTitle: "请先配置 STRM 镜像",
    },
    global: { plugins: [i18n] },
  });

  const button = wrapper.get("[data-testid='selection-generate-strm-plan']");
  expect(button.attributes("disabled")).toBeDefined();
  expect(button.attributes("title")).toBe("请先配置 STRM 镜像");
});

it("disables strm plan when no selected series is eligible", () => {
  const wrapper = mount(ReviewSelectionStrip, {
    props: {
      items: [],
      selectedCount: 1,
      planEligibleCount: 0,
      running: false,
      batchDisabled: false,
    },
    global: { plugins: [i18n] },
  });

  expect(
    wrapper.get("[data-testid='selection-generate-strm-plan']").attributes("disabled"),
  ).toBeDefined();
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && pnpm test tests/component/review-selection-strip.spec.ts`
Expected: FAIL，`selection-generate-strm-plan` 不存在。

- [ ] **Step 3: 实现按钮、props 与 emit**

- 用 `withDefaults(defineProps<...>(), { strmPlanDisabled: false })` 增加两个可选 prop。
- `defineEmits` 增加 `generateStrmPlan: []`。
- 在现有 `selection-generate-plan` 按钮之后加入：

```vue
<AppButton
  data-testid="selection-generate-strm-plan"
  :disabled="planEligibleCount === 0 || strmPlanDisabled"
  :title="planEligibleCount === 0 ? undefined : strmPlanTitle"
  @click="emit('generateStrmPlan')"
>
  {{ t("review.strmPlanGenerateSelected") }}
</AppButton>
```

- 在 `zh-CN.json` 的 `review` 下增加 `strmPlanGenerateSelected`、`strmPlanNotConfigured`、`strmPlanMovieUnsupported` 文案。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && pnpm test tests/component/review-selection-strip.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/media/ReviewSelectionStrip.vue frontend/src/i18n/zh-CN.json \
  frontend/tests/component/review-selection-strip.spec.ts
git commit -m "feat(frontend): add strm plan action to review selection"
```

---

### Task 2: ReviewPage 接入 STRM 计划

**Files:**
- Modify: `frontend/src/pages/ReviewPage.vue`
- Modify: `frontend/tests/component/review-page.spec.ts`

**Interfaces:**
- Consumes: Task 1 的 `generateStrmPlan` 事件；`createStrmPlan(libraryId, seriesIds?)`；`selectedPlanSeriesIds`。
- Produces:
  - `startSelectedStrmPlan(): Promise<void>`
  - `strmPlanDisabled` / `strmPlanDisabledReason` computed
  - `ReviewSelectionStrip` 绑定 `:strm-plan-disabled`、`:strm-plan-title`、`@generate-strm-plan`。

- [ ] **Step 1: 写失败的页面测试**

在 `review-page.spec.ts`：
- mock `@/api/libraries` 增加 `createStrmPlan: vi.fn()`。
- `library` fixture 增加 `strm` 配置。
- `beforeEach` 中 `vi.mocked(librariesApi.createStrmPlan).mockResolvedValue(planTask)`。
- 新增测试：

```ts
it("creates a strm plan from only the checked eligible series", async () => {
  vi.mocked(seriesApi.listSeries).mockImplementation(async (_id, filters) => {
    if (filters?.page_size === 1) {
      return { items: [], total: 0, page: 1, page_size: 1 };
    }
    return { items: [low, high, locked], total: 3, page: 1, page_size: 50 };
  });
  const { wrapper } = await mountPage();
  // 只勾选其中一部，库里还有另外两部未勾选。
  await wrapper.get("[data-testid='series-select-3']").setValue(true);

  await wrapper.get("[data-testid='selection-generate-strm-plan']").trigger("click");
  await flushPromises();

  expect(librariesApi.createStrmPlan).toHaveBeenCalledWith(3, [3]);
});
```

再补一个禁用测试：覆盖 `getLibrary` 返回无 `strm` 的库，断言按钮 `disabled` 且 `title` 含“配置”。

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && pnpm test tests/component/review-page.spec.ts`
Expected: FAIL，按钮不存在或 `createStrmPlan` 未调用。

- [ ] **Step 3: 实现页面接线**

- 从 `@/api/libraries` 引入 `createStrmPlan`。
- 增加：

```ts
const strmPlanDisabled = computed(() => {
  const value = library.value;
  return value === null || !value.strm || value.media_type === "movie";
});
const strmPlanDisabledReason = computed(() => {
  const value = library.value;
  if (value === null || !value.strm) return t("review.strmPlanNotConfigured");
  if (value.media_type === "movie") return t("review.strmPlanMovieUnsupported");
  return "";
});

async function startSelectedStrmPlan(): Promise<void> {
  if (selectedPlanSeriesIds.value.length === 0) return;
  try {
    const task = await createStrmPlan(libraryId, [...selectedPlanSeriesIds.value]);
    planGeneration.start(task.id);
    void Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot }),
      queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot }),
    ]);
  } catch (error) {
    const appError = normalizeError(error);
    toast.push("error", translateError(translate, appError.code, appError.message));
  }
}
```

- 在 `ReviewSelectionStrip` 上绑定：

```vue
:strm-plan-disabled="strmPlanDisabled"
:strm-plan-title="strmPlanDisabledReason"
@generate-strm-plan="startSelectedStrmPlan"
```

- [ ] **Step 4: 运行测试与检查**

Run:
```bash
cd frontend && pnpm test tests/component/review-selection-strip.spec.ts tests/component/review-page.spec.ts
cd frontend && pnpm typecheck
cd frontend && pnpm lint
```
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/pages/ReviewPage.vue frontend/tests/component/review-page.spec.ts
git commit -m "feat(frontend): wire review strm plan action"
```

---

## Self-Review Notes

- **Spec coverage:** 按钮（Task 1）、页面接线与禁用条件（Task 2）、i18n（Task 1）、测试（两任务）。
- **Review Focus tests:** 无 eligible（Task 1 测试）、未配置/电影库（Task 2 禁用测试）、混合选择只传 eligible（Task 2 调用断言）、失败 toast（沿用现有错误处理，未单独测试）。
- **Type consistency:** 事件名 `generateStrmPlan` / prop `strmPlanDisabled` / `strmPlanTitle` 在 Task 1 与 Task 2 一致。
