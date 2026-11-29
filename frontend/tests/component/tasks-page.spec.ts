import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import TaskDrawer from "@/components/tasks/TaskDrawer.vue";
import type { Library } from "@/domain/library";
import type { Task, TaskLog, TaskSummary } from "@/domain/task";
import { i18n } from "@/i18n";
import TasksPage from "@/pages/TasksPage.vue";
import { useToastStore } from "@/stores/toast";

vi.mock("@/api/tasks", () => ({
  listTasks: vi.fn(),
  cancelTask: vi.fn(),
  retryTask: vi.fn(),
  getTask: vi.fn(),
  listTaskLogs: vi.fn(),
}));

vi.mock("@/api/libraries", () => ({
  listLibraries: vi.fn(),
}));

const tasksApi = await import("@/api/tasks");
const librariesApi = await import("@/api/libraries");

const now = Date.UTC(2026, 10, 26, 12, 0, 0);

const task: Task = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.5,
  counts: { done: 5, total: 10 },
  library_id: 1,
  plan_id: null,
  retry_of_task_id: null,
  params: {},
  result: null,
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at_ms: now,
  started_at_ms: now,
  finished_at_ms: null,
};

const log: TaskLog = {
  id: 1,
  task_id: 7,
  level: "info",
  message: "任务开始: scan",
  detail: {},
  created_at_ms: now,
};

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
  stats: { series: 0, episodes: 0, unrecognized: 0, review_pending: 0, missing_files: 0 },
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

const runningTask: TaskSummary = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.5,
  counts: { done: 5, total: 10 },
  library_id: 1,
  plan_id: 4,
  error_message: null,
  created_at_ms: now - 60_000,
};

const failedTask: TaskSummary = {
  id: 8,
  type: "scrape",
  status: "failed",
  progress: 1,
  counts: {},
  library_id: 1,
  error_message: "TMDB 429",
  created_at_ms: now - 120_000,
};

const succeededTask: TaskSummary = {
  id: 9,
  type: "scan",
  status: "succeeded",
  progress: 1,
  counts: {},
  library_id: 99,
  error_message: null,
  created_at_ms: now - 180_000,
};

function page(items: TaskSummary[] = [runningTask, failedTask, succeededTask], total = 250) {
  return { items, total, page: 2, page_size: 100 };
}

async function mountPage(path = "/tasks") {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/tasks", name: "tasks", component: { template: "<div />" } },
      { path: "/libraries", name: "libraries", component: { template: "<div />" } },
      { path: "/plans/:id", name: "planDetail", component: { template: "<div />" } },
    ],
  });
  await router.push(path);
  await router.isReady();

  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, retryDelay: 0 },
      mutations: { retry: false },
    },
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(TasksPage, {
    global: { plugins: [i18n, pinia, router, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, router, pinia, queryClient };
}

function row(wrapper: Awaited<ReturnType<typeof mountPage>>["wrapper"], id: number) {
  return wrapper.get(`[data-testid="task-row-${id}"]`);
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(tasksApi.listTasks).mockResolvedValue(page());
  vi.mocked(tasksApi.cancelTask).mockResolvedValue({ ...task, cancel_requested: true });
  vi.mocked(tasksApi.retryTask).mockResolvedValue({
    ...task,
    id: 10,
    status: "pending",
    retry_of_task_id: 7,
  });
  vi.mocked(tasksApi.getTask).mockResolvedValue(task);
  vi.mocked(tasksApi.listTaskLogs).mockResolvedValue([log]);
  vi.mocked(librariesApi.listLibraries).mockResolvedValue([library]);
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("TasksPage", () => {
  it("loads filters from the URL and renders task rows", async () => {
    const { wrapper } = await mountPage("/tasks?status=failed&page=2&page_size=100");

    expect(tasksApi.listTasks).toHaveBeenCalledWith({
      status: "failed",
      page: 2,
      page_size: 100,
    });

    expect(wrapper.text()).toContain("任务中心");
    expect(row(wrapper, 7).text()).toContain("扫描");
    expect(row(wrapper, 7).text()).toContain("剧集库");
    expect(row(wrapper, 7).text()).toContain("进行中");
    expect(row(wrapper, 8).text()).toContain("TMDB 429");
    expect(row(wrapper, 9).text()).toContain("—");
  });

  it("updates the URL and resets the page when a filter changes", async () => {
    const { wrapper, router } = await mountPage("/tasks?status=failed&page=2&page_size=100");

    await wrapper.get('[data-testid="task-type-filter"]').setValue("scan");
    await flushPromises();

    expect(router.currentRoute.value.query.type).toBe("scan");
    expect(router.currentRoute.value.query.status).toBe("failed");
    expect(router.currentRoute.value.query.page).toBeUndefined();
    expect(tasksApi.listTasks).toHaveBeenLastCalledWith({
      status: "failed",
      type: "scan",
      page: 1,
      page_size: 100,
    });
  });

  it("paginates and changes the page size", async () => {
    const { wrapper, router } = await mountPage("/tasks?page=2&page_size=100");

    await wrapper.get('[data-testid="task-next-page"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.query.page).toBe("3");

    await wrapper.get('[data-testid="task-page-size"]').setValue("200");
    await flushPromises();
    expect(router.currentRoute.value.query.page).toBeUndefined();
    expect(router.currentRoute.value.query.page_size).toBe("200");
  });

  it("cancels a pending task and toasts", async () => {
    const { wrapper, pinia, queryClient } = await mountPage();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");

    await row(wrapper, 7).get('[data-testid="task-cancel-7"]').trigger("click");
    await flushPromises();

    expect(tasksApi.cancelTask).toHaveBeenCalledWith(7);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });
    expect(useToastStore(pinia).toasts.map((item) => item.message)).toContain(
      "已请求取消，任务将在当前步骤后停止",
    );
  });

  it("retries a failed task and hides actions on finished tasks", async () => {
    const { wrapper, pinia, queryClient } = await mountPage();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");

    await row(wrapper, 8).get('[data-testid="task-retry-8"]').trigger("click");
    await flushPromises();

    expect(tasksApi.retryTask).toHaveBeenCalledWith(8);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });
    expect(useToastStore(pinia).toasts.map((item) => item.message)).toContain("已创建重试任务");
    expect(row(wrapper, 9).find('[data-testid="task-cancel-9"]').exists()).toBe(false);
    expect(row(wrapper, 9).find('[data-testid="task-retry-9"]').exists()).toBe(false);
  });

  it("restores the previous filters with browser back", async () => {
    const { wrapper, router } = await mountPage("/tasks?page=2&page_size=100");

    await wrapper.get('[data-testid="task-type-filter"]').setValue("scan");
    await flushPromises();
    expect(router.currentRoute.value.query.type).toBe("scan");

    router.back();
    await flushPromises();
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(router.currentRoute.value.query.type).toBeUndefined();
    expect(router.currentRoute.value.query.page).toBe("2");
  });

  it("opens the task drawer from a row", async () => {
    const { wrapper } = await mountPage();

    await row(wrapper, 7).get('[data-testid="task-view-7"]').trigger("click");
    await flushPromises();

    expect(wrapper.findComponent(TaskDrawer).props("taskId")).toBe(7);
  });

  it("shows an empty state", async () => {
    vi.mocked(tasksApi.listTasks).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 50,
    });
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("还没有后台任务");
    expect(wrapper.text()).toContain("扫描媒体库后会在这里看到进度。");
  });

  it("links a task to its plan", async () => {
    const { wrapper, router } = await mountPage();
    await wrapper.get('[data-testid="task-plan-7"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe("/plans/4");
  });

  it("shows an error state and retries", async () => {
    vi.mocked(tasksApi.listTasks).mockRejectedValue(new AppError(50001, "服务器内部错误", 500));
    const { wrapper } = await mountPage();
    await flushPromises();
    await flushPromises();

    expect(wrapper.text()).toContain("服务器内部错误");
    expect(tasksApi.listTasks).toHaveBeenCalledTimes(2);

    const retry = wrapper.findAll("button").find((button) => button.text() === "重试");
    await retry!.trigger("click");
    await flushPromises();
    await vi.waitFor(() =>
      expect(vi.mocked(tasksApi.listTasks).mock.calls.length).toBeGreaterThanOrEqual(3),
    );
  });
});
