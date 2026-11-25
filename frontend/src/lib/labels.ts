import type { MediaType, Provider } from "@/domain/library";

export type Tone = "success" | "info" | "warning" | "danger" | "muted";

export type TaskType = "scan" | "match" | "scrape" | "plan" | "execute" | "undo" | "cleanup";

export type TaskStatus =
  "pending" | "running" | "succeeded" | "partial" | "failed" | "canceled" | "interrupted";

export type PlanStatus =
  | "draft"
  | "confirmed"
  | "executing"
  | "completed"
  | "partial"
  | "failed"
  | "canceled"
  | "undoing"
  | "undone"
  | "partially_undone";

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
