import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import TaskDrawer from "@/components/tasks/TaskDrawer.vue";
import type { Task, TaskLog } from "@/domain/task";
import { i18n } from "@/i18n";
import { useToastStore } from "@/stores/toast";

vi.mock("@/api/tasks", () => ({
  getTask: vi.fn(),
  listTaskLogs: vi.fn(),
  cancelTask: vi.fn(),
  retryTask: vi.fn(),
}));

const tasksApi = await import("@/api/tasks");

const created = Date.UTC(2026, 10, 26, 12, 0, 0);
const started = created + 1_000;
const finished = started + 5_000;

const task: Task = {
  id: 7,
  type: "scan",
  status: "succeeded",
  progress: 1,
  counts: { done: 5, total: 5 },
  library_id: 3,
  plan_id: null,
  retry_of_task_id: null,
  params: { path: "/srv/media/tv" },
  result: { indexed: 5 },
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at_ms: created,
  started_at_ms: started,
  finished_at_ms: finished,
};

const log1: TaskLog = {
  id: 1,
  task_id: 7,
  level: "info",
  message: "任务开始: scan",
  detail: { type: "scan" },
  created_at_ms: created,
};

const log2: TaskLog = {
  id: 2,
  task_id: 7,
  level: "info",
  message: "任务结束: succeeded",
  detail: {},
  created_at_ms: finished,
};

async function mountDrawer(
  options: {
    task?: Partial<Task>;
    logResponses?: TaskLog[][];
    getTaskError?: AppError;
  } = {},
) {
  const taskMock = vi.mocked(tasksApi.getTask);
  taskMock.mockReset();
  if (options.getTaskError) {
    taskMock.mockRejectedValue(options.getTaskError);
  } else {
    taskMock.mockResolvedValue({ ...task, ...options.task });
  }

  const logsMock = vi.mocked(tasksApi.listTaskLogs);
  logsMock.mockReset();
  for (const response of options.logResponses ?? [[log1, log2]]) {
    logsMock.mockResolvedValueOnce(response);
  }
  logsMock.mockResolvedValue([]);

  vi.mocked(tasksApi.cancelTask).mockResolvedValue({
    ...task,
    ...options.task,
    cancel_requested: true,
  });
  vi.mocked(tasksApi.retryTask).mockResolvedValue({
    ...task,
    ...options.task,
    id: 8,
    status: "pending",
    retry_of_task_id: 7,
  });

  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/plans/:id", name: "planDetail", component: { template: "<div />" } }],
  });
  await router.push("/");
  await router.isReady();
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(TaskDrawer, {
    props: { open: true, taskId: 7 },
    global: { plugins: [i18n, pinia, queryPlugin, router] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, pinia, queryClient };
}

function bodyText(): string {
  return document.body.textContent ?? "";
}

function findButton(text: string): HTMLButtonElement | undefined {
  return Array.from(document.querySelectorAll("button")).find((button) =>
    button.textContent?.includes(text),
  ) as HTMLButtonElement | undefined;
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  document.body.innerHTML = "";
  vi.useRealTimers();
});

describe("TaskDrawer", () => {
  it("renders the task fields, params and result", async () => {
    await mountDrawer();

    expect(bodyText()).toContain("任务 #7");
    expect(bodyText()).toContain("扫描");
    expect(bodyText()).toContain("已完成");
    expect(bodyText()).toContain("done");
    expect(bodyText()).toContain("5");
    expect(bodyText()).toContain("path");
    expect(bodyText()).toContain("/srv/media/tv");
    expect(bodyText()).toContain("indexed");
    expect(bodyText()).toContain("耗时");
    expect(bodyText()).toContain("5 秒");
  });

  it("links to the related plan", async () => {
    await mountDrawer({ task: { plan_id: 4 } });
    const link = document.querySelector<HTMLAnchorElement>('[data-testid="task-drawer-plan"]');
    expect(link?.getAttribute("href")).toBe("/plans/4");
  });

  it("renders operation logs and their levels", async () => {
    await mountDrawer();

    expect(bodyText()).toContain("操作记录");
    expect(bodyText()).toContain("任务开始: scan");
    expect(bodyText()).toContain("任务结束: succeeded");
    expect(bodyText()).toContain("信息");
  });

  it("shows an empty log state", async () => {
    await mountDrawer({ logResponses: [[]] });

    expect(bodyText()).toContain("暂无操作记录。");
  });

  it("loads logs incrementally with after_id", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const log3: TaskLog = {
      id: 3,
      task_id: 7,
      level: "info",
      message: "扫描中 5/10",
      detail: {},
      created_at_ms: finished,
    };

    const { wrapper } = await mountDrawer({
      task: { status: "running", finished_at_ms: null },
      logResponses: [[log1, log2], [log3]],
    });
    await flushPromises();

    expect(tasksApi.listTaskLogs).toHaveBeenNthCalledWith(1, 7, { after_id: 0, limit: 500 });
    await vi.advanceTimersByTimeAsync(3_000);
    await flushPromises();

    expect(tasksApi.listTaskLogs).toHaveBeenNthCalledWith(2, 7, { after_id: 2, limit: 500 });
    expect(bodyText()).toContain("扫描中 5/10");
    wrapper.unmount();
  });

  it("cancels a running task and toasts", async () => {
    const { pinia, queryClient } = await mountDrawer({
      task: { status: "running", finished_at_ms: null },
    });
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");

    findButton("取消任务")!.click();
    await flushPromises();

    expect(tasksApi.cancelTask).toHaveBeenCalledWith(7);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });
    expect(useToastStore(pinia).toasts.map((item) => item.message)).toContain(
      "已请求取消，任务将在当前步骤后停止",
    );
  });

  it("retries a failed task and emits the new task", async () => {
    const { wrapper, pinia } = await mountDrawer({ task: { status: "failed" } });

    findButton("重试")!.click();
    await flushPromises();

    expect(tasksApi.retryTask).toHaveBeenCalledWith(7);
    expect(wrapper.emitted("retried")?.[0]?.[0]).toMatchObject({ id: 8, retry_of_task_id: 7 });
    expect(useToastStore(pinia).toasts.map((item) => item.message)).toContain("已创建重试任务");
  });

  it("hides actions for a succeeded task", async () => {
    await mountDrawer();

    expect(findButton("取消任务")).toBeUndefined();
    expect(findButton("重试")).toBeUndefined();
  });

  it("shows a translated error when the task is missing", async () => {
    await mountDrawer({ getTaskError: new AppError(40401, "任务不存在", 404) });

    expect(bodyText()).toContain("资源不存在");
  });

  it("shows empty params and result states", async () => {
    await mountDrawer({ task: { params: {}, result: null } });

    expect(bodyText()).toContain("无参数");
    expect(bodyText()).toContain("无结果");
  });
});
