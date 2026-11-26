import { beforeEach, describe, expect, it } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useActivityStore } from "@/stores/activity";

beforeEach(() => setActivePinia(createPinia()));

describe("activity store", () => {
  it("moves through connecting, open and offline", () => {
    const store = useActivityStore();
    expect(store.connection).toBe("idle");

    store.markConnecting(100);
    expect(store.connection).toBe("connecting");
    expect(store.startedAt).toBe(100);

    store.markOpen(200);
    expect(store.connection).toBe("open");
    expect(store.lastEventAt).toBe(200);

    store.markOffline();
    expect(store.connection).toBe("offline");
    expect(store.isOffline).toBe(true);
  });

  it("tracks tasks without duplicates and forgets them", () => {
    const store = useActivityStore();
    store.trackTask(7);
    store.trackTask(7);
    store.trackTask(8);
    expect(store.trackedTaskIds).toEqual([7, 8]);

    store.untrackTask(7);
    expect(store.trackedTaskIds).toEqual([8]);

    store.reset();
    expect(store.connection).toBe("idle");
    expect(store.trackedTaskIds).toEqual([]);
    expect(store.lastEventAt).toBeNull();
  });
});
