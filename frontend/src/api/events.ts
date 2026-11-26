import type { ZodType } from "zod";
import {
  planFinishedEventSchema,
  planProgressEventSchema,
  taskFinishedEventSchema,
  taskProgressEventSchema,
  type PlanFinishedEvent,
  type PlanProgressEvent,
  type TaskFinishedEvent,
  type TaskProgressEvent,
} from "@/domain/event";

export interface EventHandlers {
  onOpen?(): void;
  onError?(): void;
  onHeartbeat?(): void;
  onResync?(): void;
  onTaskProgress?(event: TaskProgressEvent): void;
  onTaskFinished?(event: TaskFinishedEvent): void;
  onPlanProgress?(event: PlanProgressEvent): void;
  onPlanFinished?(event: PlanFinishedEvent): void;
}

function parseEvent<T>(schema: ZodType<T>, event: MessageEvent): T | null {
  try {
    const parsed: unknown = JSON.parse(event.data);
    const result = schema.safeParse(parsed);
    return result.success ? result.data : null;
  } catch {
    return null;
  }
}

export function connectEvents(handlers: EventHandlers, url = "/api/v1/events"): EventSource | null {
  if (typeof EventSource === "undefined") return null;

  const source = new EventSource(url, { withCredentials: true });

  source.addEventListener("task.progress", (event) => {
    const payload = parseEvent(taskProgressEventSchema, event as MessageEvent);
    if (payload) handlers.onTaskProgress?.(payload);
  });
  source.addEventListener("task.finished", (event) => {
    const payload = parseEvent(taskFinishedEventSchema, event as MessageEvent);
    if (payload) handlers.onTaskFinished?.(payload);
  });
  source.addEventListener("plan.progress", (event) => {
    const payload = parseEvent(planProgressEventSchema, event as MessageEvent);
    if (payload) handlers.onPlanProgress?.(payload);
  });
  source.addEventListener("plan.finished", (event) => {
    const payload = parseEvent(planFinishedEventSchema, event as MessageEvent);
    if (payload) handlers.onPlanFinished?.(payload);
  });
  source.addEventListener("heartbeat", () => handlers.onHeartbeat?.());
  source.addEventListener("resync", () => handlers.onResync?.());

  source.onopen = () => handlers.onOpen?.();
  source.onerror = () => handlers.onError?.();

  return source;
}
