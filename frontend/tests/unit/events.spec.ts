import { afterEach, describe, expect, it, vi } from "vitest";
import { connectEvents } from "@/api/events";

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

afterEach(() => {
  vi.unstubAllGlobals();
  FakeEventSource.instances = [];
});

describe("connectEvents", () => {
  it("returns null when EventSource is unavailable", () => {
    vi.stubGlobal("EventSource", undefined);
    expect(connectEvents({})).toBeNull();
  });

  it("connects with credentials and dispatches parsed events", () => {
    vi.stubGlobal("EventSource", FakeEventSource);
    const onTaskProgress = vi.fn();
    const onTaskFinished = vi.fn();
    const onHeartbeat = vi.fn();
    const onResync = vi.fn();

    connectEvents({ onTaskProgress, onTaskFinished, onHeartbeat, onResync });
    const source = FakeEventSource.instances[0]!;
    expect(source.url).toBe("/api/v1/events");
    expect(source.init?.withCredentials).toBe(true);

    source.emit("task.progress", {
      task_id: 7,
      type: "scan",
      status: "running",
      progress: 0.5,
      counts: {},
      message: "扫描中",
    });
    source.emit("task.finished", { task_id: 7, type: "scan", status: "succeeded", error: null });
    source.emit("heartbeat", {});
    source.emit("resync", {});

    expect(onTaskProgress).toHaveBeenCalledWith(
      expect.objectContaining({ task_id: 7, progress: 0.5 }),
    );
    expect(onTaskFinished).toHaveBeenCalledWith(expect.objectContaining({ status: "succeeded" }));
    expect(onHeartbeat).toHaveBeenCalledTimes(1);
    expect(onResync).toHaveBeenCalledTimes(1);
  });

  it("ignores malformed payloads", () => {
    vi.stubGlobal("EventSource", FakeEventSource);
    const onTaskProgress = vi.fn();
    connectEvents({ onTaskProgress });
    const source = FakeEventSource.instances[0]!;

    source.emit("task.progress", { task_id: "not-a-number" });
    source.listeners.get("task.progress")![0]!(new MessageEvent("task.progress", { data: "{" }));

    expect(onTaskProgress).not.toHaveBeenCalled();
  });

  it("forwards open and error", () => {
    vi.stubGlobal("EventSource", FakeEventSource);
    const onOpen = vi.fn();
    const onError = vi.fn();
    connectEvents({ onOpen, onError });
    const source = FakeEventSource.instances[0]!;

    source.onopen?.();
    source.onerror?.();

    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(onError).toHaveBeenCalledTimes(1);
  });
});
