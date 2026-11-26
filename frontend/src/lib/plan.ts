import type { PlanAction, PlanItem, PlanItemStatus, PlanSummary } from "@/domain/plan";

export type PlanActionKind = "confirm" | "execute" | "retryFailed" | "undo";

export interface PlanActionAvailability {
  canConfirm: boolean;
  canExecute: boolean;
  canRetryFailed: boolean;
  canUndo: boolean;
  primary: PlanActionKind | null;
}

export interface PlanItemFilters {
  status?: PlanItemStatus;
  action?: PlanAction;
  seriesId?: number;
}

export interface PlanSeriesOption {
  id: number;
  title: string;
}

export function planActionAvailability(
  plan: Pick<PlanSummary, "kind" | "status">,
  options: { readOnly: boolean },
): PlanActionAvailability {
  if (plan.kind !== "apply") {
    return {
      canConfirm: false,
      canExecute: false,
      canRetryFailed: false,
      canUndo: false,
      primary: null,
    };
  }

  const writeAllowed = !options.readOnly;
  const canConfirm = plan.status === "draft";
  const canExecute = writeAllowed && plan.status === "confirmed";
  const canRetryFailed = writeAllowed && (plan.status === "partial" || plan.status === "failed");
  const canUndo = writeAllowed && (plan.status === "completed" || plan.status === "partial");

  let primary: PlanActionKind | null = null;
  if (canConfirm) {
    primary = "confirm";
  } else if (canExecute) {
    primary = "execute";
  } else if (canRetryFailed) {
    primary = "retryFailed";
  } else if (canUndo) {
    primary = "undo";
  }

  return { canConfirm, canExecute, canRetryFailed, canUndo, primary };
}

export function filterPlanItems(items: readonly PlanItem[], filters: PlanItemFilters): PlanItem[] {
  return items.filter((item) => {
    if (filters.status !== undefined && item.status !== filters.status) return false;
    if (filters.action !== undefined && item.action !== filters.action) return false;
    if (filters.seriesId !== undefined && item.series_id !== filters.seriesId) return false;
    return true;
  });
}

export function planSeriesOptions(items: readonly PlanItem[]): PlanSeriesOption[] {
  const byId = new Map<number, string>();
  for (const item of items) {
    if (item.series_id === null || byId.has(item.series_id)) continue;
    const title = item.series_title?.trim() || `#${item.series_id}`;
    byId.set(item.series_id, title);
  }
  return [...byId.entries()]
    .map(([id, title]) => ({ id, title }))
    .sort((left, right) => left.title.localeCompare(right.title, "zh-CN"));
}

export function planItemCounts(items: readonly PlanItem[]): Record<PlanItemStatus, number> {
  const counts: Record<PlanItemStatus, number> = {
    pending: 0,
    skipped: 0,
    succeeded: 0,
    failed: 0,
    undone: 0,
  };
  for (const item of items) counts[item.status] += 1;
  return counts;
}

export function planSidecarCounts(items: readonly PlanItem[]): { nfo: number; images: number } {
  let nfo = 0;
  let images = 0;
  for (const item of items) {
    if (item.sidecars.episode_nfo !== null) nfo += 1;
    if (item.sidecars.series_nfo !== null) nfo += 1;
    images += item.sidecars.images.length;
  }
  return { nfo, images };
}

export function pathBasename(path: string | null): string {
  if (!path) return "";
  const parts = path.split("/").filter(Boolean);
  return parts.length > 0 ? (parts[parts.length - 1] ?? "") : "";
}
