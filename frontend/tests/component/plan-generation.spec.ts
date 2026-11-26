import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { defineComponent, h, type App } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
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

const Host = defineComponent({
  setup() {
    const generation = usePlanGeneration({ onReady: ready });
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
  return mount(Host, { global: { plugins: [queryPlugin] } });
}

beforeEach(() => {
  vi.clearAllMocks();
  ready.mockReset();
});

afterEach(() => {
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
    const wrapper = mountHost();
    await wrapper.get('[data-testid="start"]').trigger("click");
    await flushPromises();
    await vi.waitFor(() => expect(ready).toHaveBeenCalledWith(42));
  });

  it("does not navigate when the plan task fails", async () => {
    vi.mocked(tasksApi.getTask).mockResolvedValue({
      ...task,
      status: "failed",
      progress: 1,
      error_message: "没有可执行的文件",
    });
    const wrapper = mountHost();
    await wrapper.get('[data-testid="start"]').trigger("click");
    await flushPromises();
    await vi.waitFor(() => expect(tasksApi.getTask).toHaveBeenCalledWith(9));
    expect(ready).not.toHaveBeenCalled();
  });
});
