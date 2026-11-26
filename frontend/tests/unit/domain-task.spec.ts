import { describe, expect, it } from "vitest";
import { taskDetailSchema, taskLogSchema, taskSummarySchema } from "@/domain/task";

const base = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.5,
  created_at_ms: 1,
} as const;

describe("task schemas", () => {
  it("fills detail defaults when optional fields are absent", () => {
    const task = taskDetailSchema.parse(base);
    expect(task).toMatchObject({
      library_id: null,
      plan_id: null,
      retry_of_task_id: null,
      counts: {},
      params: {},
      result: null,
      error_code: null,
      error_message: null,
      cancel_requested: false,
      started_at_ms: null,
      finished_at_ms: null,
    });
  });

  it("keeps list summaries tolerant of missing optional fields", () => {
    expect(taskSummarySchema.parse(base)).toMatchObject({ id: 7, counts: {} });
  });

  it("parses a task log entry", () => {
    expect(
      taskLogSchema.parse({
        id: 1,
        task_id: 7,
        level: "info",
        message: "任务开始: scan",
        detail: { type: "scan" },
        created_at_ms: 2,
      }),
    ).toMatchObject({ message: "任务开始: scan", detail: { type: "scan" } });
  });

  it("rejects a malformed task", () => {
    expect(() => taskDetailSchema.parse({ ...base, status: "unknown" })).toThrow();
  });
});
