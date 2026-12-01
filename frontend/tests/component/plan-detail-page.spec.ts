import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import type { Library } from "@/domain/library";
import { planDetailSchema, type PlanDetail } from "@/domain/plan";
import { taskDetailSchema } from "@/domain/task";
import { i18n } from "@/i18n";
import PlanDetailPage from "@/pages/PlanDetailPage.vue";

vi.mock("@/api/plans", () => ({
  getPlan: vi.fn(),
  confirmPlan: vi.fn(),
  executePlan: vi.fn(),
  undoPlan: vi.fn(),
  retryFailedPlanItems: vi.fn(),
}));

vi.mock("@/api/libraries", () => ({
  getLibrary: vi.fn(),
}));

vi.mock("@/api/tasks", () => ({
  listTasks: vi.fn(),
  getTask: vi.fn(),
  cancelTask: vi.fn(),
}));

const plansApi = await import("@/api/plans");
const librariesApi = await import("@/api/libraries");
const tasksApi = await import("@/api/tasks");

const library: Library = {
  id: 3,
  name: "剧集库",
  endpoint_id: 1,
  root_path: "/srv/media/tv",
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
  stats: { series: 5, episodes: 20, unrecognized: 0, review_pending: 0, missing_files: 0 },
  last_scan_at_ms: null,
  created_at_ms: 1,
  updated_at_ms: 1,
  execution_concurrency: 4,
  write_options: {
    nfo: true,
    images: {
      enabled: true,
      poster: true,
      fanart: true,
      season_poster: true,
      thumb: true,
    },
  },
};

const plan = planDetailSchema.parse({
  id: 42,
  library_id: 3,
  mode: "archive",
  status: "draft",
  summary: { items: 3, rename: 1, archive: 2 },
  created_at_ms: 1,
  items: [
    {
      id: 1,
      media_file_id: 4,
      series_id: 7,
      series_title: "Show",
      action: "archive",
      status: "pending",
      src_path: "/tv/Show.S01E01.mkv",
      dst_path: "/tv/Show/Season 01/Show.S01E01.mkv",
      sidecars: {
        episode_nfo: { dst: "/tv/Show/Season 01/Show.S01E01.nfo" },
        images: [],
      },
    },
    {
      id: 2,
      media_file_id: 5,
      series_id: 7,
      series_title: "Show",
      action: "archive",
      status: "pending",
      src_path: "/tv/Show.S01E02.mkv",
      dst_path: "/tv/Show/Season 01/Show.S01E02.mkv",
      sidecars: {
        episode_nfo: null,
        images: [],
      },
    },
    {
      id: 3,
      media_file_id: 6,
      series_id: null,
      series_title: null,
      action: "rename",
      status: "pending",
      src_path: "/tv/Other.mkv",
      dst_path: "/tv/Other.mkv",
      sidecars: { episode_nfo: null, images: [] },
    },
  ],
  series_sidecars: [
    {
      id: 1,
      series_id: 7,
      series_title: "Show",
      folder_path: "/tv/Show",
      kind: "series_nfo",
      dst: "/tv/Show/tvshow.nfo",
      status: "pending",
    },
  ],
});

const executeTask = taskDetailSchema.parse({
  id: 9,
  type: "execute",
  status: "running",
  progress: 0.5,
  counts: { done: 1, total: 3 },
  library_id: 3,
  plan_id: 42,
  created_at_ms: 1,
});

async function mountPage(path = "/plans/42") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, retryDelay: 0 }, mutations: { retry: false } },
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/plans", name: "plans", component: { template: "<div />" } },
      { path: "/plans/:id", name: "planDetail", component: { template: "<div />" } },
      { path: "/libraries/:id", name: "libraryDetail", component: { template: "<div />" } },
    ],
  });
  await router.push(path);
  await router.isReady();
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(PlanDetailPage, {
    global: { plugins: [i18n, pinia, router, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, router, queryClient };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(plansApi.getPlan).mockResolvedValue(plan);
  vi.mocked(librariesApi.getLibrary).mockResolvedValue(library);
  vi.mocked(tasksApi.getTask).mockResolvedValue(executeTask);
  vi.mocked(tasksApi.listTasks).mockResolvedValue({
    items: [],
    total: 0,
    page: 1,
    page_size: 50,
  });
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("PlanDetailPage", () => {
  it("renders the plan KPI strip and sticky action bar", async () => {
    const { wrapper } = await mountPage("/plans/42");
    expect(wrapper.get('[data-testid="plan-summary"]').find(".stats").exists()).toBe(true);
    expect(wrapper.findAll('[data-testid^="plan-kpi-"]').length).toBeGreaterThanOrEqual(4);
    expect(wrapper.get(".plan-action-bar").classes()).toEqual(
      expect.arrayContaining([
        "sticky",
        "bottom-[calc(3.5rem+env(safe-area-inset-bottom))]",
        "lg:bottom-0",
      ]),
    );
    expect(wrapper.find('[data-testid="plan-title"]').exists()).toBe(true);
  });

  it("allows executing a strm plan with a read-only source and writable mirror", async () => {
    vi.mocked(plansApi.getPlan).mockResolvedValue(
      planDetailSchema.parse({
        ...plan,
        kind: "strm",
        mode: "local_mirror",
        status: "confirmed",
      }),
    );
    vi.mocked(librariesApi.getLibrary).mockResolvedValue({
      ...library,
      effective_writable: false,
      read_only_reason: "源库只读",
      strm: {
        mode: "local_mirror",
        endpoint_id: 2,
        root_path: "/mirror/tv",
        write_options: {
          nfo: true,
          poster: true,
          fanart: false,
          season_poster: false,
          thumb: false,
        },
        artifact_count: 0,
        destination_writable: true,
      },
    });

    const { wrapper } = await mountPage("/plans/42");

    expect(
      wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled"),
    ).toBeUndefined();
  });

  it("loads a plan, renders header, summary and ledger", async () => {
    const { wrapper } = await mountPage("/plans/42");
    expect(wrapper.get('[data-testid="plan-title"]').text()).toContain("执行计划 #42");
    expect(wrapper.get('[data-testid="plan-status"]').text()).toContain("草稿");
    expect(wrapper.get('[data-testid="plan-kpi-total"]').text()).toContain("3");
    expect(wrapper.get('[data-testid="plan-series-sidecars"]').text()).toContain("剧集级产物");
    expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(3);
  });

  it("shows the read-only banner and disabled write actions", async () => {
    vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "confirmed" });
    vi.mocked(librariesApi.getLibrary).mockResolvedValue({
      ...library,
      effective_writable: false,
      read_only_reason: "驱动只读",
    });
    const { wrapper } = await mountPage("/plans/42");
    expect(wrapper.text()).toContain("只读媒体库");
    expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled")).toBeDefined();
    expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("title")).toContain(
      "驱动只读",
    );
  });

  it("disables retry and undo on a read-only partial plan", async () => {
    vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "partial" });
    vi.mocked(librariesApi.getLibrary).mockResolvedValue({
      ...library,
      effective_writable: false,
      read_only_reason: "驱动只读",
    });
    const { wrapper } = await mountPage("/plans/42");
    for (const id of ["plan-action-retry", "plan-action-undo"]) {
      const button = wrapper.get(`[data-testid="${id}"]`);
      expect(button.attributes("disabled")).toBeDefined();
      expect(button.attributes("title")).toContain("驱动只读");
    }
  });

  it("renders an undo plan with a link to the original plan", async () => {
    vi.mocked(plansApi.getPlan).mockResolvedValue({
      ...plan,
      id: 43,
      kind: "undo",
      status: "undone",
      undo_of_plan_id: 41,
    });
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
        { ...plan.items[0]!, status: "succeeded" },
        { ...plan.items[1]!, status: "failed" },
        { ...plan.items[2]!, status: "skipped" },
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
    await vi.waitFor(() => expect(wrapper.text()).toContain("执行计划不存在"));
    expect(wrapper.find(".error-state button").exists()).toBe(true);
  });

  it("arms, requires the checkbox and confirms the plan", async () => {
    vi.mocked(plansApi.confirmPlan).mockResolvedValue({ ...plan, status: "confirmed" });
    const { wrapper } = await mountPage("/plans/42");
    await wrapper.get('[data-testid="plan-action-confirm"]').trigger("click");
    expect(wrapper.find('[data-testid="confirm-arm"]').exists()).toBe(true);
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
    expect(document.body.textContent).toContain("目标被其他文件占用时默认跳过");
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

  it("shows progress for an executing plan and cancels its task", async () => {
    vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "executing" });
    vi.mocked(tasksApi.listTasks).mockResolvedValue({
      items: [{ ...executeTask, plan_id: 42 }],
      total: 1,
      page: 1,
      page_size: 50,
    });
    vi.mocked(tasksApi.cancelTask).mockResolvedValue({ ...executeTask, cancel_requested: true });
    const { wrapper } = await mountPage("/plans/42");
    expect(wrapper.find('[data-testid="plan-task-strip"]').exists()).toBe(true);
    await wrapper.get('[data-testid="plan-task-cancel"]').trigger("click");
    document.querySelector<HTMLButtonElement>('[data-testid="plan-cancel-confirm"]')!.click();
    await flushPromises();
    expect(tasksApi.cancelTask).toHaveBeenCalledWith(9);
  });

  it("opens the task drawer from the plan task strip", async () => {
    vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "executing" });
    vi.mocked(tasksApi.listTasks).mockResolvedValue({
      items: [{ ...executeTask, plan_id: 42 }],
      total: 1,
      page: 1,
      page_size: 50,
    });
    vi.mocked(tasksApi.getTask).mockResolvedValue(executeTask);
    const { wrapper } = await mountPage("/plans/42");
    await wrapper.get('[data-testid="plan-task-view"]').trigger("click");
    await flushPromises();
    expect(tasksApi.getTask).toHaveBeenCalledWith(9);
  });

  it("reacts when the route id changes", async () => {
    vi.mocked(plansApi.getPlan).mockImplementation(async (id) => {
      if (id === 43) {
        return { ...plan, id: 43, kind: "undo", status: "undone", undo_of_plan_id: 41 };
      }
      return { ...plan, id: 41, status: "completed" };
    });
    const { wrapper, router } = await mountPage("/plans/43");
    expect(wrapper.get('[data-testid="plan-title"]').text()).toContain("撤销记录 #43");

    await router.push("/plans/41");
    await flushPromises();

    await vi.waitFor(() =>
      expect(wrapper.get('[data-testid="plan-title"]').text()).toContain("执行计划 #41"),
    );
    expect(plansApi.getPlan).toHaveBeenCalledWith(41);
  });

  it("shows execute errors inside the confirmation dialog", async () => {
    vi.mocked(plansApi.getPlan).mockResolvedValue({ ...plan, status: "confirmed" });
    vi.mocked(plansApi.executePlan).mockRejectedValue(
      new AppError(40901, "计划状态不允许执行", 409),
    );
    const { wrapper } = await mountPage("/plans/42");
    await wrapper.get('[data-testid="plan-action-execute"]').trigger("click");
    document.querySelector<HTMLButtonElement>('[data-testid="plan-execute-confirm"]')!.click();
    await flushPromises();

    await vi.waitFor(() =>
      expect(document.querySelector('[role="alertdialog"]')?.textContent).toContain(
        "操作与当前状态冲突",
      ),
    );
  });
});
