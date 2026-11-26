import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { nextTick, type App } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ActivityPill from "@/components/shell/ActivityPill.vue";
import TaskDrawer from "@/components/tasks/TaskDrawer.vue";
import type { Task, TaskSummary } from "@/domain/task";
import { i18n } from "@/i18n";
import { useActivityStore } from "@/stores/activity";

vi.mock("@/api/tasks", () => ({
  listTasks: vi.fn(),
  getTask: vi.fn(),
  listTaskLogs: vi.fn(),
  cancelTask: vi.fn(),
  retryTask: vi.fn(),
}));

const tasksApi = await import("@/api/tasks");

const runningTask: TaskSummary = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.72,
  counts: { done: 72, total: 100 },
  created_at_ms: 1,
};

const secondRunningTask: TaskSummary = {
  id: 9,
  type: "match",
  status: "running",
  progress: 0.4,
  counts: {},
  created_at_ms: 2,
};

const failedTask: TaskSummary = {
  id: 8,
  type: "scrape",
  status: "failed",
  progress: 1,
  counts: {},
  error_message: "TMDB 429",
  created_at_ms: 3,
};

const taskDetail: Task = {
  id: 7,
  type: "scan",
  library_id: 1,
  plan_id: null,
  retry_of_task_id: null,
  status: "running",
  progress: 0.72,
  counts: { done: 72, total: 100 },
  params: {},
  result: null,
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at_ms: 1,
  started_at_ms: 1,
  finished_at_ms: null,
};

async function mountPill(
  options: {
    running?: TaskSummary[];
    runningTotal?: number;
    failed?: TaskSummary[];
    failedTotal?: number;
  } = {},
) {
  const running = options.running ?? [];
  const failed = options.failed ?? [];
  vi.mocked(tasksApi.listTasks).mockImplementation(async (filters) => {
    if (filters?.status === "running") {
      return {
        items: running,
        total: options.runningTotal ?? running.length,
        page: 1,
        page_size: 100,
      };
    }
    return {
      items: failed,
      total: options.failedTotal ?? failed.length,
      page: 1,
      page_size: 1,
    };
  });
  vi.mocked(tasksApi.getTask).mockResolvedValue(taskDetail);
  vi.mocked(tasksApi.listTaskLogs).mockResolvedValue([]);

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
  const wrapper = mount(ActivityPill, { global: { plugins: [i18n, pinia, queryPlugin] } });
  await flushPromises();
  return { wrapper, pinia };
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("ActivityPill", () => {
  it("shows idle when there is no task", async () => {
    const { wrapper } = await mountPill();

    expect(wrapper.get('[data-testid="activity-pill"]').text()).toContain("空闲");
    expect(wrapper.get('[data-testid="activity-pill"]').attributes("data-tone")).toBe("muted");
    expect(wrapper.get('[data-testid="activity-pill"]').attributes("disabled")).toBeDefined();
  });

  it("does not announce the ticking percent through a live region", async () => {
    const { wrapper } = await mountPill({ running: [runningTask], runningTotal: 1 });

    expect(wrapper.find('[data-testid="activity-pill"] [aria-live]').exists()).toBe(false);
  });

  it("shows the running count and the highest progress", async () => {
    const { wrapper } = await mountPill({
      running: [runningTask, secondRunningTask],
      runningTotal: 2,
    });

    expect(wrapper.get('[data-testid="activity-pill"]').text()).toContain(
      "2 个任务运行中，最高 72%",
    );
    expect(wrapper.get('[data-testid="activity-pill"]').attributes("data-tone")).toBe("info");
  });

  it("shows running and failed together", async () => {
    const { wrapper } = await mountPill({
      running: [runningTask],
      runningTotal: 1,
      failed: [failedTask],
      failedTotal: 1,
    });

    expect(wrapper.get('[data-testid="activity-pill"]').text()).toContain(
      "1 个任务运行中，1 个失败",
    );
    expect(wrapper.get('[data-testid="activity-pill"]').attributes("data-tone")).toBe("danger");
  });

  it("shows failed when nothing is running", async () => {
    const { wrapper } = await mountPill({ failed: [failedTask], failedTotal: 1 });

    expect(wrapper.get('[data-testid="activity-pill"]').text()).toContain("1 个任务失败");
    expect(wrapper.get('[data-testid="activity-pill"]').attributes("data-tone")).toBe("danger");
  });

  it("shows offline even while tasks are tracked", async () => {
    const { wrapper, pinia } = await mountPill({ running: [runningTask], runningTotal: 1 });
    useActivityStore(pinia).markOffline();
    await nextTick();

    expect(wrapper.get('[data-testid="activity-pill"]').text()).toContain("离线，正在重连");
    expect(wrapper.get('[data-testid="activity-pill"]').attributes("data-tone")).toBe("danger");
  });

  it("opens the drawer for the current task, preferring a running one", async () => {
    const { wrapper } = await mountPill({
      running: [runningTask],
      runningTotal: 1,
      failed: [failedTask],
      failedTotal: 1,
    });

    await wrapper.get('[data-testid="activity-pill"]').trigger("click");
    await flushPromises();

    expect(wrapper.findComponent(TaskDrawer).props("taskId")).toBe(7);
  });
});
