import { queryKeys } from "@/api/query-keys";
import type { TaskSummary } from "@/domain/task";
import type { TaskStatus, TaskType } from "@/lib/labels";

export function canCancel(status: TaskStatus): boolean {
  return status === "pending" || status === "running";
}

export function canRetry(status: TaskStatus): boolean {
  return (
    status === "failed" || status === "canceled" || status === "interrupted" || status === "partial"
  );
}

export function planIdForTask(task: Pick<TaskSummary, "plan_id" | "result">): number | null {
  if (typeof task.plan_id === "number") return task.plan_id;
  const resultPlanId = task.result?.plan_id;
  return typeof resultPlanId === "number" ? resultPlanId : null;
}

export function progressPercent(progress: number): number {
  return Math.round(Math.min(1, Math.max(0, progress)) * 100);
}

export type DurationText =
  | { key: "duration.seconds"; seconds: number }
  | { key: "duration.minutes"; minutes: number; seconds: number }
  | { key: "duration.hours"; hours: number; minutes: number };

export function durationText(ms: number): DurationText {
  const totalSeconds = Math.max(0, Math.floor(ms / 1_000));
  if (totalSeconds < 60) return { key: "duration.seconds", seconds: totalSeconds };
  if (totalSeconds < 3_600) {
    return {
      key: "duration.minutes",
      minutes: Math.floor(totalSeconds / 60),
      seconds: totalSeconds % 60,
    };
  }
  return {
    key: "duration.hours",
    hours: Math.floor(totalSeconds / 3_600),
    minutes: Math.floor((totalSeconds % 3_600) / 60),
  };
}

export function activeDurationMs(
  task: Pick<TaskSummary, "status" | "started_at_ms" | "finished_at_ms" | "created_at_ms">,
  now = Date.now(),
): number {
  const start = task.started_at_ms ?? task.created_at_ms;
  const end = task.finished_at_ms ?? now;
  return Math.max(0, end - start);
}

const INVALIDATIONS: Record<TaskType, readonly (readonly string[])[]> = {
  scan: [queryKeys.libraries, queryKeys.libraryRoot, queryKeys.seriesRoot, queryKeys.tasksRoot],
  match: [queryKeys.seriesRoot, queryKeys.tasksRoot],
  scrape: [queryKeys.seriesRoot, queryKeys.tasksRoot],
  plan: [queryKeys.plansRoot, queryKeys.tasksRoot],
  execute: [queryKeys.planRoot, queryKeys.plansRoot, queryKeys.tasksRoot],
  undo: [queryKeys.planRoot, queryKeys.plansRoot, queryKeys.tasksRoot],
  cleanup: [queryKeys.tasksRoot],
};

export function invalidationsForTaskType(type: TaskType): readonly (readonly string[])[] {
  return INVALIDATIONS[type];
}
