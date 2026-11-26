import type { MediaType, Provider } from "@/domain/library";
import type { PlanAction, PlanItemStatus, PlanKind, PlanMode, PlanStatus } from "@/domain/plan";
import type { SeriesState } from "@/domain/series";

export type { PlanAction, PlanItemStatus, PlanKind, PlanMode, PlanStatus } from "@/domain/plan";

export type Tone = "success" | "info" | "warning" | "danger" | "muted";

export type TaskType = "scan" | "match" | "scrape" | "plan" | "execute" | "undo" | "cleanup";

export type TaskStatus =
  "pending" | "running" | "succeeded" | "partial" | "failed" | "canceled" | "interrupted";

export type SourceType = "local" | "openlist";

export function mediaTypeLabelKey(mediaType: MediaType): string {
  return `mediaType.${mediaType}`;
}

export function sourceTypeLabelKey(type: SourceType): string {
  return type === "local" ? "source.typeLocal" : "source.typeOpenlist";
}

export function providerLabelKey(provider: Provider): string {
  return `provider.${provider}`;
}

export function taskTypeLabelKey(type: TaskType): string {
  return `taskType.${type}`;
}

export function taskStatusLabelKey(status: TaskStatus): string {
  return `taskStatus.${status}`;
}

export function planStatusLabelKey(status: PlanStatus): string {
  return `planStatus.${status}`;
}

export function planKindLabelKey(kind: PlanKind): string {
  return `plan.kind.${kind}`;
}

export function planModeLabelKey(mode: PlanMode): string {
  return `planMode.${mode}`;
}

export function planActionLabelKey(action: PlanAction): string {
  return `plan.action.${action}`;
}

export function planItemStatusLabelKey(status: PlanItemStatus): string {
  return `plan.itemStatus.${status}`;
}

export function seriesStateLabelKey(state: SeriesState): string {
  return `seriesState.${state}`;
}

export function toneForSeriesState(state: SeriesState): Tone {
  switch (state) {
    case "unmatched":
      return "danger";
    case "low_confidence":
      return "warning";
    case "matched":
      return "success";
    case "locked":
      return "info";
    case "ignored":
      return "muted";
  }
}

export function confidenceTone(value: number | null): Tone {
  if (value === null) return "muted";
  if (value >= 0.85) return "success";
  if (value >= 0.6) return "warning";
  return "danger";
}

export function confidenceLabelKey(value: number | null): string {
  if (value === null) return "confidence.unknown";
  if (value >= 0.85) return "confidence.high";
  if (value >= 0.6) return "confidence.medium";
  return "confidence.low";
}

export function parseStateLabelKey(state: string): string {
  if (state === "parsed" || state === "unrecognized" || state === "manual") {
    return `parseState.${state}`;
  }
  return "parseState.unknown";
}

export function indexStateLabelKey(state: string): string {
  if (state === "active" || state === "missing") {
    return `indexState.${state}`;
  }
  return "indexState.unknown";
}

export function toneForTaskStatus(status: TaskStatus): Tone {
  switch (status) {
    case "running":
      return "info";
    case "succeeded":
      return "success";
    case "partial":
    case "interrupted":
      return "warning";
    case "failed":
      return "danger";
    case "pending":
    case "canceled":
      return "muted";
  }
}

export function toneForPlanStatus(status: PlanStatus): Tone {
  switch (status) {
    case "confirmed":
    case "executing":
    case "undoing":
      return "info";
    case "completed":
      return "success";
    case "partial":
    case "partially_undone":
      return "warning";
    case "failed":
      return "danger";
    case "draft":
    case "canceled":
    case "undone":
      return "muted";
  }
}

export function toneForPlanItemStatus(status: PlanItemStatus): Tone {
  switch (status) {
    case "succeeded":
      return "success";
    case "skipped":
      return "warning";
    case "failed":
      return "danger";
    case "pending":
    case "undone":
      return "muted";
  }
}
