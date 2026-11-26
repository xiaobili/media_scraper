import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { defineComponent, h, type App } from "vue";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useTaskActivity } from "@/composables/useTaskActivity";
import type { TaskSummary } from "@/domain/task";
import { i18n } from "@/i18n";

vi.mock("@/api/tasks", () => ({
  listTasks: vi.fn(),
}));

const tasksApi = await import("@/api/tasks");

const runningTask: TaskSummary = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.5,
  counts: { done: 5, total: 10 },
  created_at_ms: 1,
};

const failedTask: TaskSummary = {
  id: 8,
  type: "scrape",
  status: "failed",
  progress: 1,
  counts: {},
  created_at_ms: 2,
};

async function mountHarness() {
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
  let result!: ReturnType<typeof useTaskActivity>;
  const Harness = defineComponent({
    setup() {
      result = useTaskActivity();
      return () => h("div");
    },
  });
  mount(Harness, { global: { plugins: [i18n, pinia, queryPlugin] } });
  await flushPromises();
  return { result, queryClient };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("useTaskActivity", () => {
  it("exposes running and failed counts plus a current task", async () => {
    vi.mocked(tasksApi.listTasks).mockImplementation(async (filters) => {
      if (filters?.status === "running") {
        return { items: [runningTask], total: 2, page: 1, page_size: 100 };
      }
      return { items: [failedTask], total: 1, page: 1, page_size: 1 };
    });

    const { result } = await mountHarness();

    expect(result.runningCount.value).toBe(2);
    expect(result.failedCount.value).toBe(1);
    expect(result.currentTask.value?.id).toBe(7);
  });

  it("falls back to the failed task and empty counts on errors", async () => {
    vi.mocked(tasksApi.listTasks).mockImplementation(async (filters) => {
      if (filters?.status === "running") throw new Error("offline");
      return { items: [failedTask], total: 1, page: 1, page_size: 1 };
    });

    const { result } = await mountHarness();

    expect(result.runningTasks.value).toEqual([]);
    expect(result.runningCount.value).toBe(0);
    expect(result.failedCount.value).toBe(1);
    expect(result.currentTask.value?.id).toBe(8);
  });
});
