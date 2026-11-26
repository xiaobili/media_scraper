import { useQueryClient } from "@tanstack/vue-query";
import { onMounted, onScopeDispose } from "vue";
import { useI18n } from "vue-i18n";
import { connectEvents, type EventHandlers } from "@/api/events";
import { queryKeys } from "@/api/query-keys";
import type { PagedData } from "@/domain/page";
import type {
  PlanFinishedEvent,
  PlanProgressEvent,
  TaskFinishedEvent,
  TaskProgressEvent,
} from "@/domain/event";
import type { TaskSummary } from "@/domain/task";
import { taskStatusLabelKey, taskTypeLabelKey } from "@/lib/labels";
import { invalidationsForTaskType } from "@/lib/task";
import { useActivityStore } from "@/stores/activity";
import { useToastStore, type ToastTone } from "@/stores/toast";

export interface UseTaskEventsOptions {
  enabled?: boolean;
  now?: () => number;
}

const THROTTLE_MS = 500;
const WATCHDOG_MS = 15_000;
const WATCHDOG_INTERVAL_MS = 5_000;
const POLL_INTERVAL_MS = 5_000;
const FINISH_INVALIDATE_DELAY_MS = 600;

interface PendingProgress {
  event: TaskProgressEvent;
  timer: ReturnType<typeof setTimeout>;
}

type TaskPatch = Partial<Pick<TaskSummary, "status" | "progress" | "counts">>;

function toneForFinished(status: TaskFinishedEvent["status"]): ToastTone {
  if (status === "succeeded") return "success";
  if (status === "failed") return "error";
  return "info";
}

export function useTaskEvents(options: UseTaskEventsOptions = {}): { stop(): void } {
  const enabled = options.enabled ?? true;
  const now = options.now ?? Date.now;
  const queryClient = useQueryClient();
  const store = useActivityStore();
  const toast = useToastStore();
  const { t } = useI18n();

  let source: EventSource | null = null;
  let watchdog: ReturnType<typeof setInterval> | null = null;
  let polling: ReturnType<typeof setInterval> | null = null;
  let started = false;

  const pending = new Map<number, PendingProgress>();
  const lastWrite = new Map<number, number>();
  const finishTimers = new Set<ReturnType<typeof setTimeout>>();

  function updateCaches(taskId: number, patch: TaskPatch): void {
    queryClient.setQueryData<TaskSummary | undefined>(queryKeys.task(taskId), (old) =>
      old ? { ...old, ...patch } : old,
    );
    queryClient.setQueriesData<PagedData<TaskSummary> | undefined>(
      { queryKey: queryKeys.tasksRoot },
      (old) => {
        if (!old) return old;
        return {
          ...old,
          items: old.items.map((item) => (item.id === taskId ? { ...item, ...patch } : item)),
        };
      },
    );
  }

  function applyProgress(event: TaskProgressEvent): void {
    updateCaches(event.task_id, {
      status: event.status,
      progress: event.progress,
      counts: event.counts,
    });
  }

  function flushProgress(taskId: number): void {
    const entry = pending.get(taskId);
    if (!entry) return;
    clearTimeout(entry.timer);
    pending.delete(taskId);
    lastWrite.set(taskId, now());
    applyProgress(entry.event);
  }

  function scheduleProgress(event: TaskProgressEvent): void {
    const taskId = event.task_id;
    const previousWrite = lastWrite.get(taskId);
    const current = now();

    if (previousWrite === undefined || current - previousWrite >= THROTTLE_MS) {
      const existing = pending.get(taskId);
      if (existing) {
        clearTimeout(existing.timer);
        pending.delete(taskId);
      }
      lastWrite.set(taskId, current);
      applyProgress(event);
      return;
    }

    const existing = pending.get(taskId);
    if (existing) clearTimeout(existing.timer);

    const timer = setTimeout(() => {
      pending.delete(taskId);
      lastWrite.set(taskId, now());
      applyProgress(event);
    }, THROTTLE_MS);
    pending.set(taskId, { event, timer });
  }

  function markAlive(): void {
    store.touch(now());
    if (store.isOffline) {
      store.markOpen(now());
      stopPolling();
    }
  }

  function invalidate(key: readonly unknown[]): void {
    void queryClient.invalidateQueries({ queryKey: key });
  }

  function pollOnce(): void {
    if (document.hidden) return;
    invalidate(queryKeys.tasksRoot);
    for (const taskId of store.trackedTaskIds) {
      invalidate(queryKeys.task(taskId));
      invalidate(queryKeys.taskLogs(taskId));
    }
  }

  function startPolling(): void {
    if (polling !== null) return;
    polling = setInterval(pollOnce, POLL_INTERVAL_MS);
  }

  function stopPolling(): void {
    if (polling !== null) {
      clearInterval(polling);
      polling = null;
    }
  }

  function checkWatchdog(): void {
    if (store.isOffline) return;
    const lastEvent = store.lastEventAt ?? store.startedAt;
    if (lastEvent !== null && now() - lastEvent > WATCHDOG_MS) {
      store.markOffline();
      startPolling();
    }
  }

  function onVisibilityChange(): void {
    if (!document.hidden && store.isOffline) pollOnce();
  }

  function handleTaskProgress(event: TaskProgressEvent): void {
    markAlive();
    store.trackTask(event.task_id);
    scheduleProgress(event);
  }

  function handleTaskFinished(event: TaskFinishedEvent): void {
    flushProgress(event.task_id);
    markAlive();
    updateCaches(event.task_id, { status: event.status });
    store.untrackTask(event.task_id);

    toast.push(
      toneForFinished(event.status),
      t("activity.taskFinished", {
        type: t(taskTypeLabelKey(event.type)),
        status: t(taskStatusLabelKey(event.status)),
      }),
    );

    const timer = setTimeout(() => {
      finishTimers.delete(timer);
      for (const key of invalidationsForTaskType(event.type)) invalidate(key);
      invalidate(queryKeys.task(event.task_id));
      invalidate(queryKeys.taskLogs(event.task_id));
    }, FINISH_INVALIDATE_DELAY_MS);
    finishTimers.add(timer);
  }

  function handlePlanProgress(_event: PlanProgressEvent): void {
    markAlive();
    invalidate(queryKeys.planRoot);
    invalidate(queryKeys.plansRoot);
  }

  function handlePlanFinished(_event: PlanFinishedEvent): void {
    markAlive();
    invalidate(queryKeys.planRoot);
    invalidate(queryKeys.plansRoot);
  }

  function handleResync(): void {
    markAlive();
    for (const key of [
      queryKeys.libraries,
      queryKeys.libraryRoot,
      queryKeys.tasksRoot,
      queryKeys.plansRoot,
      queryKeys.planRoot,
      queryKeys.seriesRoot,
    ]) {
      invalidate(key);
    }
    for (const taskId of store.trackedTaskIds) {
      invalidate(queryKeys.task(taskId));
      invalidate(queryKeys.taskLogs(taskId));
    }
  }

  function handleOpen(): void {
    store.markOpen(now());
    stopPolling();
    for (const key of [
      queryKeys.tasksRoot,
      queryKeys.plansRoot,
      queryKeys.libraries,
      queryKeys.libraryRoot,
    ]) {
      invalidate(key);
    }
  }

  function handleError(): void {
    store.markOffline();
    startPolling();
  }

  const handlers: EventHandlers = {
    onOpen: handleOpen,
    onError: handleError,
    onHeartbeat: markAlive,
    onResync: handleResync,
    onTaskProgress: handleTaskProgress,
    onTaskFinished: handleTaskFinished,
    onPlanProgress: handlePlanProgress,
    onPlanFinished: handlePlanFinished,
  };

  function start(): void {
    if (!enabled || typeof EventSource === "undefined") return;
    started = true;
    store.markConnecting(now());
    source = connectEvents(handlers);
    if (!source) {
      started = false;
      store.reset();
      return;
    }
    watchdog = setInterval(checkWatchdog, WATCHDOG_INTERVAL_MS);
    document.addEventListener("visibilitychange", onVisibilityChange);
  }

  function stop(): void {
    if (!started) return;
    started = false;
    source?.close();
    source = null;
    if (watchdog !== null) {
      clearInterval(watchdog);
      watchdog = null;
    }
    stopPolling();
    for (const entry of pending.values()) clearTimeout(entry.timer);
    pending.clear();
    lastWrite.clear();
    for (const timer of finishTimers) clearTimeout(timer);
    finishTimers.clear();
    document.removeEventListener("visibilitychange", onVisibilityChange);
    store.reset();
  }

  onMounted(start);
  onScopeDispose(stop);

  return { stop };
}
