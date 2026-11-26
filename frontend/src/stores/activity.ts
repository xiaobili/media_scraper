import { defineStore } from "pinia";
import { computed, ref } from "vue";

export type ConnectionState = "idle" | "connecting" | "open" | "offline";

export const useActivityStore = defineStore("activity", () => {
  const connection = ref<ConnectionState>("idle");
  const lastEventAt = ref<number | null>(null);
  const startedAt = ref<number | null>(null);
  const trackedTaskIds = ref<number[]>([]);

  const isOffline = computed(() => connection.value === "offline");

  function markConnecting(now = Date.now()): void {
    connection.value = "connecting";
    startedAt.value = now;
    lastEventAt.value = null;
  }

  function markOpen(now = Date.now()): void {
    connection.value = "open";
    lastEventAt.value = now;
  }

  function markOffline(): void {
    connection.value = "offline";
  }

  function touch(now = Date.now()): void {
    lastEventAt.value = now;
  }

  function trackTask(id: number): void {
    if (!trackedTaskIds.value.includes(id)) {
      trackedTaskIds.value = [...trackedTaskIds.value, id];
    }
  }

  function untrackTask(id: number): void {
    trackedTaskIds.value = trackedTaskIds.value.filter((value) => value !== id);
  }

  function reset(): void {
    connection.value = "idle";
    lastEventAt.value = null;
    startedAt.value = null;
    trackedTaskIds.value = [];
  }

  return {
    connection,
    lastEventAt,
    startedAt,
    trackedTaskIds,
    isOffline,
    markConnecting,
    markOpen,
    markOffline,
    touch,
    trackTask,
    untrackTask,
    reset,
  };
});
