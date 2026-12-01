import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { defineComponent, h, type App } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { queryKeys } from "@/api/query-keys";
import { usePlanGeneration } from "@/composables/usePlanGeneration";
import { taskDetailSchema } from "@/domain/task";

vi.mock("@/api/tasks", () => ({
  getTask: vi.fn(),
}));

const tasksApi = await import("@/api/tasks");

const task = taskDetailSchema.parse({
  id: 9,
  type: "plan",
  status: "pending",
  progress: 0,
  library_id: 3,
  created_at_ms: 1,
});

const ready = vi.fn();
const noChanges = vi.fn();
let activeWrapper: ReturnType<typeof mount> | null = null;

const Host = defineComponent({
  setup() {
    const generation = usePlanGeneration({
      onReady: ready,
      onNoChanges: noChanges,
    });
    return () =>
      h("button", { "data-testid": "start", onClick: () => generation.start(9) }, "start");
  },
});

function mountHost() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, retryDelay: 0 } },
  });
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(Host, { global: { plugins: [queryPlugin] } });
  activeWrapper = wrapper;
  return { wrapper, queryClient };
}

beforeEach(() => {
  vi.clearAllMocks();
  ready.mockReset();
  noChanges.mockReset();
});

afterEach(() => {
  activeWrapper?.unmount();
  activeWrapper = null;
  document.body.innerHTML = "";
});

describe("usePlanGeneration", () => {
  it("navigates once the plan task exposes result.plan_id", async () => {
    vi.mocked(tasksApi.getTask).mockResolvedValue({
      ...task,
      status: "succeeded",
      result: { plan_id: 42 },
      progress: 1,
    });
    const { wrapper } = mountHost();
    await wrapper.get('[data-testid="start"]').trigger("click");
    await flushPromises();
    await vi.waitFor(() => expect(ready).toHaveBeenCalledWith(42));
  });

  it("refetches when SSE marks the task succeeded without result.plan_id", async () => {
    vi.mocked(tasksApi.getTask)
      .mockResolvedValueOnce({ ...task, status: "pending" })
      .mockResolvedValueOnce({
        ...task,
        status: "succeeded",
        result: { plan_id: 42 },
        progress: 1,
      });
    const { wrapper, queryClient } = mountHost();
    await wrapper.get('[data-testid="start"]').trigger("click");
    await flushPromises();
    expect(tasksApi.getTask).toHaveBeenCalledTimes(1);

    queryClient.setQueryData(queryKeys.task(9), {
      ...task,
      status: "succeeded",
      progress: 1,
      result: null,
    });
    await flushPromises();

    await vi.waitFor(() => expect(tasksApi.getTask).toHaveBeenCalledTimes(2));
    await vi.waitFor(() => expect(ready).toHaveBeenCalledWith(42));
  });

  it("polls a pending plan task until it succeeds", async () => {
    vi.useFakeTimers();
    vi.mocked(tasksApi.getTask)
      .mockResolvedValueOnce({ ...task, status: "pending" })
      .mockResolvedValueOnce({
        ...task,
        status: "succeeded",
        result: { plan_id: 42 },
        progress: 1,
      });
    const { wrapper } = mountHost();
    await wrapper.get('[data-testid="start"]').trigger("click");
    await flushPromises();
    expect(tasksApi.getTask).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(1_600);
    await flushPromises();

    expect(tasksApi.getTask).toHaveBeenCalledTimes(2);
    expect(ready).toHaveBeenCalledWith(42);
    vi.useRealTimers();
  });

  it("reports a successful no-change task without navigating", async () => {
    vi.mocked(tasksApi.getTask).mockResolvedValue({
      ...task,
      status: "succeeded",
      progress: 1,
      result: {
        items: 0,
        message: "镜像已是最新，没有需要变更的条目",
      },
    });
    const { wrapper } = mountHost();
    await wrapper.get('[data-testid="start"]').trigger("click");
    await flushPromises();

    await vi.waitFor(() =>
      expect(noChanges).toHaveBeenCalledWith("镜像已是最新，没有需要变更的条目"),
    );
    expect(ready).not.toHaveBeenCalled();
  });

  it("does not navigate when the plan task fails", async () => {
    vi.mocked(tasksApi.getTask).mockResolvedValue({
      ...task,
      status: "failed",
      progress: 1,
      error_message: "没有可执行的文件",
    });
    const { wrapper } = mountHost();
    await wrapper.get('[data-testid="start"]').trigger("click");
    await flushPromises();
    await vi.waitFor(() => expect(tasksApi.getTask).toHaveBeenCalledWith(9));
    expect(ready).not.toHaveBeenCalled();
  });
});
