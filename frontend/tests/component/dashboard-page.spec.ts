import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import ScanDialog from "@/components/libraries/ScanDialog.vue";
import TaskDrawer from "@/components/tasks/TaskDrawer.vue";
import type { Library } from "@/domain/library";
import type { PlanSummary } from "@/domain/plan";
import type { Source } from "@/domain/source";
import type { Task, TaskSummary } from "@/domain/task";
import { i18n } from "@/i18n";
import DashboardPage from "@/pages/DashboardPage.vue";

vi.mock("@/api/libraries", () => ({
  listLibraries: vi.fn(),
}));

vi.mock("@/api/sources", () => ({
  listSources: vi.fn(),
}));

vi.mock("@/api/tasks", () => ({
  listTasks: vi.fn(),
  scanLibrary: vi.fn(),
  getTask: vi.fn(),
  listTaskLogs: vi.fn(),
  cancelTask: vi.fn(),
  retryTask: vi.fn(),
}));

vi.mock("@/api/plans", () => ({
  listPlanSummaries: vi.fn(),
}));

const librariesApi = await import("@/api/libraries");
const sourcesApi = await import("@/api/sources");
const tasksApi = await import("@/api/tasks");
const plansApi = await import("@/api/plans");

const now = Date.UTC(2026, 10, 26, 12, 0, 0);

const library: Library = {
  id: 1,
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
  stats: { series: 5, episodes: 20, unrecognized: 1, review_pending: 18, missing_files: 0 },
  last_scan_at_ms: Date.now() - 5 * 60_000,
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

const readOnlyLibrary: Library = {
  ...library,
  id: 2,
  name: "动漫库",
  root_path: "/anime",
  media_type: "anime",
  effective_writable: false,
  read_only_reason: "驱动只读",
  stats: { series: 3, episodes: 12, unrecognized: 0, review_pending: 0, missing_files: 0 },
  last_scan_at_ms: null,
};

const source: Source = {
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

const failedTask: TaskSummary = {
  id: 8,
  type: "scan",
  status: "failed",
  progress: 1,
  counts: {},
  library_id: 1,
  error_message: "OpenList 403",
  created_at_ms: now - 120_000,
};

const runningTask: TaskSummary = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.72,
  counts: { done: 72, total: 100 },
  library_id: 1,
  error_message: null,
  created_at_ms: now - 60_000,
};

const draftPlan: PlanSummary = {
  id: 42,
  library_id: 1,
  kind: "apply",
  mode: "archive",
  status: "draft",
  undo_of_plan_id: null,
  summary: { items: 128 },
  created_at_ms: now - 180_000,
  confirmed_at_ms: null,
  executed_at_ms: null,
  undone_at_ms: null,
};

const taskDetail: Task = {
  id: 8,
  type: "scan",
  library_id: 1,
  plan_id: null,
  retry_of_task_id: null,
  status: "failed",
  progress: 1,
  counts: {},
  params: {},
  result: null,
  error_code: "TASK_FAILED",
  error_message: "OpenList 403",
  cancel_requested: false,
  created_at_ms: now,
  started_at_ms: now,
  finished_at_ms: now,
};

async function mountPage() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "dashboard", component: { template: "<div />" } },
      { path: "/libraries", name: "libraries", component: { template: "<div />" } },
      { path: "/libraries/new", name: "libraryNew", component: { template: "<div />" } },
      { path: "/libraries/:id", name: "libraryDetail", component: { template: "<div />" } },
      { path: "/libraries/:id/review", name: "review", component: { template: "<div />" } },
      { path: "/plans/:id", name: "planDetail", component: { template: "<div />" } },
      { path: "/sources", name: "sources", component: { template: "<div />" } },
    ],
  });
  await router.push("/");
  await router.isReady();

  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(DashboardPage, {
    global: { plugins: [i18n, pinia, router, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, router, pinia, queryClient };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(librariesApi.listLibraries).mockResolvedValue([library, readOnlyLibrary]);
  vi.mocked(sourcesApi.listSources).mockResolvedValue([source]);
  vi.mocked(tasksApi.listTasks).mockImplementation(async (filters) => {
    if (filters?.status === "failed") {
      return { items: [failedTask], total: 1, page: 1, page_size: 5 };
    }
    return { items: [runningTask], total: 1, page: 1, page_size: 5 };
  });
  vi.mocked(tasksApi.getTask).mockResolvedValue(taskDetail);
  vi.mocked(tasksApi.listTaskLogs).mockResolvedValue([]);
  vi.mocked(tasksApi.scanLibrary).mockResolvedValue(taskDetail);
  vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
    items: [draftPlan],
    total: 2,
    page: 1,
    page_size: 5,
  });
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("DashboardPage", () => {
  it("renders five real KPI cells", async () => {
    const { wrapper } = await mountPage();

    expect(wrapper.get('[data-testid="kpi-review"]').text()).toContain("18");
    expect(wrapper.get('[data-testid="kpi-plans"]').text()).toContain("2");
    expect(wrapper.get('[data-testid="kpi-running"]').text()).toContain("1");
    expect(wrapper.get('[data-testid="kpi-failed"]').text()).toContain("1");
    expect(wrapper.get('[data-testid="kpi-libraries"]').text()).toContain("2");
  });

  it("shows a danger banner only when failed tasks exist", async () => {
    const { wrapper } = await mountPage();
    expect(wrapper.get('[data-testid="dashboard-alert"]').classes()).toContain("alert-error");

    vi.mocked(tasksApi.listTasks).mockImplementation(async (filters) => {
      if (filters?.status === "failed") {
        return { items: [], total: 0, page: 1, page_size: 5 };
      }
      return { items: [runningTask], total: 1, page: 1, page_size: 5 };
    });
    const { wrapper: quiet } = await mountPage();
    expect(quiet.find('[data-testid="dashboard-alert"]').exists()).toBe(false);
  });

  it("renders the library matrix with real fields", async () => {
    const { wrapper } = await mountPage();

    const matrix = wrapper.get('[data-testid="library-matrix"]');
    expect(matrix.get("table").classes()).toEqual(
      expect.arrayContaining(["table", "table-sm"]),
    );
    expect(matrix.text()).toContain("剧集库");
    expect(matrix.text()).toContain("20");
    expect(wrapper.find('[data-testid="dashboard-queue"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="dashboard-progress"]').exists()).toBe(true);
  });

  it("renders task tabs from real task lists", async () => {
    const { wrapper } = await mountPage();

    const tabs = wrapper.get('[data-testid="dashboard-tabs"]');
    expect(tabs.text()).toContain("任务流水");
    expect(tabs.text()).toContain("失败任务");
  });

  it("renders the work queue counts and ordering", async () => {
    const { wrapper } = await mountPage();

    expect(wrapper.get('[data-testid="dashboard-count-review"]').text()).toBe("18");
    expect(wrapper.get('[data-testid="dashboard-count-plans"]').text()).toBe("2");
    expect(wrapper.get('[data-testid="dashboard-count-running"]').text()).toBe("1");
    expect(wrapper.get('[data-testid="dashboard-count-failed"]').text()).toBe("1");

    const rows = wrapper.findAll('[data-testid^="dashboard-queue-"]');
    expect(rows.map((row) => row.attributes("data-testid"))).toEqual([
      "dashboard-queue-failed-8",
      "dashboard-queue-review-1",
      "dashboard-queue-plan-42",
      "dashboard-queue-running-7",
    ]);
    expect(wrapper.text()).not.toContain("阶段 0");
  });

  it("opens the task drawer from failed and running rows", async () => {
    const { wrapper } = await mountPage();

    await wrapper.get('[data-testid="dashboard-queue-failed-8"]').get("button").trigger("click");
    expect(wrapper.findComponent(TaskDrawer).props("taskId")).toBe(8);

    await wrapper.get('[data-testid="dashboard-queue-running-7"]').get("button").trigger("click");
    expect(wrapper.findComponent(TaskDrawer).props("taskId")).toBe(7);
  });

  it("routes review rows to the workbench and draft plan rows to the plan detail", async () => {
    const { wrapper, router } = await mountPage();

    await wrapper.get('[data-testid="dashboard-queue-review-1"]').get("button").trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe("/libraries/1/review");

    await router.push("/");
    await flushPromises();
    const planButton = wrapper.get('[data-testid="dashboard-plan-42"]');
    expect(planButton.text()).toBe("查看计划");
    await planButton.trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe("/plans/42");
  });

  it("renders the library shelf with stats, read-only state and scan actions", async () => {
    const { wrapper } = await mountPage();

    const row = wrapper.get('[data-testid="dashboard-library-row-1"]');
    expect(row.text()).toContain("剧集库");
    expect(row.text()).toContain("电视剧");
    expect(row.text()).toContain("本地 NAS");
    expect(row.text()).toContain("/srv/media/tv");
    expect(row.text()).toContain("5 剧集 / 20 单集 / 18 待审核");
    expect(row.text()).toContain("5 分钟前");

    const readOnlyRow = wrapper.get('[data-testid="dashboard-library-row-2"]');
    expect(readOnlyRow.text()).toContain("只读");
    expect(readOnlyRow.text()).toContain("驱动只读");
    expect(
      readOnlyRow.get('[data-testid="dashboard-scan-2"]').attributes("disabled"),
    ).toBeUndefined();
    expect(wrapper.get('[data-testid="dashboard-shelf-review-1"]').text()).toBe("审核");
  });

  it("routes the shelf review button to the workbench", async () => {
    const { wrapper, router } = await mountPage();
    await wrapper.get('[data-testid="dashboard-shelf-review-1"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe("/libraries/1/review");
  });

  it("opens the scan dialog and invalidates after a scan starts", async () => {
    const { wrapper, queryClient } = await mountPage();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");

    await wrapper.get('[data-testid="dashboard-scan-1"]').trigger("click");
    const dialog = wrapper.findComponent(ScanDialog);
    expect(dialog.props("open")).toBe(true);
    expect(dialog.props("library")).toMatchObject({ id: 1 });

    dialog.vm.$emit("started", taskDetail);
    await flushPromises();

    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.libraries });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.library(1) });
  });

  it("shows an unavailable plan row when the library is unknown", async () => {
    const planWithoutLibrary: PlanSummary = {
      ...draftPlan,
      library_id: 999,
    };
    vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
      items: [planWithoutLibrary],
      total: 1,
      page: 1,
      page_size: 5,
    });
    const { wrapper } = await mountPage();

    const planRow = wrapper.get('[data-testid="dashboard-queue-plan-42"]');
    expect(planRow.text()).toContain("—");
    expect(planRow.find("button").exists()).toBe(false);
  });

  it("shows the no-source empty state", async () => {
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([]);
    vi.mocked(sourcesApi.listSources).mockResolvedValue([]);
    const { wrapper, router } = await mountPage();

    expect(wrapper.text()).toContain("先添加媒体源端点");
    await wrapper.get('a[href="/sources"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe("/sources");
  });

  it("shows the create-library empty state when sources exist", async () => {
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([]);
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("还没有媒体库");
    expect(wrapper.get('a[href="/libraries/new"]')).toBeTruthy();
  });

  it("shows an empty queue state", async () => {
    vi.mocked(tasksApi.listTasks).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
    });
    vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
    });
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([
      { ...library, stats: { ...library.stats, review_pending: 0 } },
    ]);
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("当前没有需要处理的工作。");
  });

  it("shows a page error when libraries fail to load", async () => {
    vi.mocked(librariesApi.listLibraries).mockRejectedValue(
      new AppError(50001, "服务器内部错误", 500),
    );
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("服务器内部错误");
  });

  it("degrades the queue without hiding the library shelf", async () => {
    vi.mocked(tasksApi.listTasks).mockRejectedValue(new AppError(50001, "服务器内部错误", 500));
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("无法加载工作队列");
    expect(wrapper.get('[data-testid="dashboard-library-row-1"]').text()).toContain("剧集库");
  });
});