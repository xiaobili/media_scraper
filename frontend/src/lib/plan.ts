import type { PlanAction, PlanDetail, PlanItem, PlanItemStatus, PlanSummary } from "@/domain/plan";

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
  if (plan.kind !== "apply" && plan.kind !== "strm") {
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

export interface PlanKpi {
  total: number;
  rename: number;
  archive: number;
  failed: number;
  completed: number;
  skipped: number;
  undone: number;
  pending: number;
  strmCreate: number;
  strmUpdate: number;
  strmDelete: number;
  conflicts: number;
}

export function planKpi(plan: Pick<PlanDetail, "kind" | "summary" | "items">): PlanKpi {
  const counts = planItemCounts(plan.items);
  const strmChanges = plan.items.flatMap(
    (item) => item.sidecars?.strm?.changes ?? [],
  );
  const countChanges = (change: string): number =>
    strmChanges.filter((item) => item.change === change).length;
  return {
    total: plan.summary.items ?? plan.items.length,
    rename: plan.summary.rename ?? plan.items.filter((item) => item.action === "rename").length,
    archive: plan.summary.archive ?? plan.items.filter((item) => item.action === "archive").length,
    failed: counts.failed,
    completed: counts.succeeded,
    skipped: counts.skipped,
    undone: counts.undone,
    pending: counts.pending,
    strmCreate: plan.summary.strm_create ?? countChanges("create"),
    strmUpdate: plan.summary.strm_update ?? countChanges("update"),
    strmDelete: plan.summary.strm_delete ?? countChanges("delete"),
    conflicts: plan.summary.conflicts ?? countChanges("conflict"),
  };
}

export function planSidecarCounts(plan: Pick<PlanDetail, "items" | "series_sidecars">): {
  nfo: number;
  images: number;
} {
  const nfo = new Set<string>();
  const images = new Set<string>();
  for (const item of plan.items) {
    if (item.sidecars.episode_nfo !== null) nfo.add(item.sidecars.episode_nfo.dst);
    for (const image of item.sidecars.images) images.add(image.dst);
  }
  for (const sidecar of plan.series_sidecars) {
    if (sidecar.kind === "series_nfo") nfo.add(sidecar.dst);
    else images.add(sidecar.dst);
  }
  return { nfo: nfo.size, images: images.size };
}

export function pathBasename(path: string | null): string {
  if (!path) return "";
  const parts = path.split("/").filter(Boolean);
  return parts.length > 0 ? (parts[parts.length - 1] ?? "") : "";
}
