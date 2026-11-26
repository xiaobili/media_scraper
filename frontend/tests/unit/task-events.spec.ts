import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { defineComponent, h, type App } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { queryKeys } from "@/api/query-keys";
import { useTaskEvents } from "@/composables/useTaskEvents";
import { i18n } from "@/i18n";
import { useActivityStore } from "@/stores/activity";

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  readonly listeners = new Map<string, ((event: MessageEvent) => void)[]>();
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  closed = false;

  constructor(
    readonly url: string,
    readonly init?: EventSourceInit,
  ) {
    FakeEventSource.instances.push(this);
  }

  addEventListener(name: string, listener: (event: MessageEvent) => void): void {
    const list = this.listeners.get(name) ?? [];
    list.push(listener);
    this.listeners.set(name, list);
  }

  emit(name: string, data: unknown): void {
    for (const listener of this.listeners.get(name) ?? []) {
      listener(new MessageEvent(name, { data: JSON.stringify(data) }));
    }
  }

  close(): void {
    this.closed = true;
  }
}

async function mountHarness(options: { enabled?: boolean } = {}) {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-11-26T00:00:00Z"));
  FakeEventSource.instances = [];
  vi.stubGlobal("EventSource", FakeEventSource);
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
  const Harness = defineComponent({
    setup() {
      useTaskEvents(options);
      return () => h("div");
    },
  });
  const wrapper = mount(Harness, { global: { plugins: [i18n, pinia, queryPlugin] } });
  await Promise.resolve();
  return { wrapper, queryClient, store: useActivityStore(pinia) };
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  FakeEventSource.instances = [];
  document.body.innerHTML = "";
});

describe("useTaskEvents", () => {
  it("does nothing when disabled", async () => {
    const { store } = await mountHarness({ enabled: false });
    expect(FakeEventSource.instances).toHaveLength(0);
    expect(store.connection).toBe("idle");
  });

  it("updates task caches from progress events", async () => {
    const { queryClient, store } = await mountHarness();
    queryClient.setQueryData(queryKeys.tasks({ status: "running", page_size: 100 }), {
      items: [
        { id: 7, type: "scan", status: "running", progress: 0.1, counts: {}, created_at_ms: 1 },
      ],
      total: 1,
      page: 1,
      page_size: 100,
    });
    queryClient.setQueryData(queryKeys.task(7), {
      id: 7,
      type: "scan",
      status: "running",
      progress: 0.1,
      counts: {},
      created_at_ms: 1,
    });

    FakeEventSource.instances[0]!.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.5,
      counts: { done: 5, total: 10 },
      message: "扫描中 5/10",
    });

    expect(queryClient.getQueryData(queryKeys.task(7))).toMatchObject({ progress: 0.5 });
    expect(
      queryClient.getQueryData(queryKeys.tasks({ status: "running", page_size: 100 })),
    ).toMatchObject({
      items: [{ id: 7, progress: 0.5, counts: { done: 5, total: 10 } }],
    });
    expect(store.trackedTaskIds).toContain(7);
  });

  it("coalesces progress updates to one cache write per 500ms", async () => {
    const { queryClient } = await mountHarness();
    queryClient.setQueryData(queryKeys.task(7), {
      id: 7,
      type: "scan",
      status: "running",
      progress: 0,
      counts: {},
      created_at_ms: 1,
    });
    const source = FakeEventSource.instances[0]!;

    source.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.2,
      counts: {},
    });
    source.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.4,
      counts: {},
    });
    expect(queryClient.getQueryData(queryKeys.task(7))).toMatchObject({ progress: 0.2 });

    await vi.advanceTimersByTimeAsync(500);
    expect(queryClient.getQueryData(queryKeys.task(7))).toMatchObject({ progress: 0.4 });
  });

  it("does not let a superseded trailing event overwrite a newer leading write", async () => {
    const { queryClient } = await mountHarness();
    queryClient.setQueryData(queryKeys.task(7), {
      id: 7,
      type: "scan",
      status: "running",
      progress: 0,
      counts: {},
      created_at_ms: 1,
    });
    const source = FakeEventSource.instances[0]!;

    source.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.1,
      counts: {},
    });
    await vi.advanceTimersByTimeAsync(100);
    source.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.3,
      counts: {},
    });
    await vi.advanceTimersByTimeAsync(400);
    source.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.5,
      counts: {},
    });
    await vi.advanceTimersByTimeAsync(200);

    expect(queryClient.getQueryData(queryKeys.task(7))).toMatchObject({ progress: 0.5 });
  });

  it("flushes the latest progress, not a superseded one, when the task finishes", async () => {
    const { queryClient } = await mountHarness();
    queryClient.setQueryData(queryKeys.task(7), {
      id: 7,
      type: "scan",
      status: "running",
      progress: 0,
      counts: {},
      created_at_ms: 1,
    });
    const source = FakeEventSource.instances[0]!;

    source.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.1,
      counts: {},
    });
    await vi.advanceTimersByTimeAsync(100);
    source.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.3,
      counts: {},
    });
    await vi.advanceTimersByTimeAsync(400);
    source.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.5,
      counts: {},
    });
    source.emit("task.finished", {
      task_id: 7,
      type: "scan",
      status: "succeeded",
      error: null,
    });
    await vi.advanceTimersByTimeAsync(1_000);

    expect(queryClient.getQueryData(queryKeys.task(7))).toMatchObject({
      progress: 0.5,
      status: "succeeded",
    });
  });

  it("invalidates tracked task details and logs on resync", async () => {
    const { queryClient, store } = await mountHarness();
    store.trackTask(7);
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");

    FakeEventSource.instances[0]!.emit("resync", {});

    const keys = invalidate.mock.calls.map(
      (call) => (call[0] as { queryKey?: readonly unknown[] } | undefined)?.queryKey,
    );
    expect(keys).toEqual(
      expect.arrayContaining([
        queryKeys.task(7),
        queryKeys.taskLogs(7),
        queryKeys.seriesRoot,
        queryKeys.tasksRoot,
      ]),
    );
  });

  it("invalidates by task type 600ms after task.finished", async () => {
    const { queryClient } = await mountHarness();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");

    FakeEventSource.instances[0]!.emit("task.finished", {
      task_id: 7,
      type: "execute",
      status: "succeeded",
      error: null,
    });
    expect(invalidate).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(600);

    const keys = invalidate.mock.calls.map(
      (call) => (call[0] as { queryKey?: readonly unknown[] } | undefined)?.queryKey,
    );
    expect(keys).toEqual(
      expect.arrayContaining([
        queryKeys.planRoot,
        queryKeys.plansRoot,
        queryKeys.tasksRoot,
        queryKeys.taskLogs(7),
      ]),
    );
  });

  it("goes offline on error and polls every 5s, pausing while hidden", async () => {
    const { queryClient, store } = await mountHarness();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");
    FakeEventSource.instances[0]!.onerror?.();
    expect(store.connection).toBe("offline");

    await vi.advanceTimersByTimeAsync(5_000);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });

    invalidate.mockClear();
    Object.defineProperty(document, "hidden", { configurable: true, value: true });
    await vi.advanceTimersByTimeAsync(5_000);
    expect(invalidate).not.toHaveBeenCalled();
    Object.defineProperty(document, "hidden", { configurable: true, value: false });
  });

  it("marks offline when no heartbeat arrives for 15s", async () => {
    const { store } = await mountHarness();
    expect(store.connection).toBe("connecting");
    await vi.advanceTimersByTimeAsync(21_000);
    expect(store.connection).toBe("offline");
  });

  it("returns online and stops polling on heartbeat", async () => {
    const { store } = await mountHarness();
    FakeEventSource.instances[0]!.onerror?.();
    expect(store.connection).toBe("offline");

    FakeEventSource.instances[0]!.emit("heartbeat", {});
    expect(store.connection).toBe("open");
  });

  it("stops polling when the stream reopens", async () => {
    const { queryClient, store } = await mountHarness();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");

    FakeEventSource.instances[0]!.onerror?.();
    await vi.advanceTimersByTimeAsync(5_000);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });

    FakeEventSource.instances[0]!.onopen?.();
    expect(store.connection).toBe("open");
    invalidate.mockClear();
    await vi.advanceTimersByTimeAsync(5_000);

    expect(invalidate).not.toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });
  });

  it("invalidates plan queries for plan events", async () => {
    const { queryClient } = await mountHarness();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");
    const source = FakeEventSource.instances[0]!;

    source.emit("plan.progress", {
      plan_id: 4,
      status: "running",
      done: 1,
      total: 2,
      failed: 0,
    });
    source.emit("plan.finished", { plan_id: 4, status: "completed", summary: {} });

    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.planRoot });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.plansRoot });
  });

  it("polls immediately when the page becomes visible while offline", async () => {
    const { queryClient } = await mountHarness();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");
    FakeEventSource.instances[0]!.onerror?.();
    invalidate.mockClear();

    Object.defineProperty(document, "hidden", { configurable: true, value: false });
    document.dispatchEvent(new Event("visibilitychange"));

    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });
  });

  it("closes the source and resets the store on unmount", async () => {
    const { wrapper, store } = await mountHarness();
    wrapper.unmount();
    expect(FakeEventSource.instances[0]!.closed).toBe(true);
    expect(store.connection).toBe("idle");
  });
});
