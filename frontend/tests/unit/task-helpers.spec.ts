import { describe, expect, it } from "vitest";
import { queryKeys } from "@/api/query-keys";
import {
  activeDurationMs,
  canCancel,
  canRetry,
  durationText,
  invalidationsForTaskType,
  planIdForTask,
  progressPercent,
} from "@/lib/task";

describe("task actions", () => {
  it("allows cancel only for pending and running", () => {
    expect(canCancel("pending")).toBe(true);
    expect(canCancel("running")).toBe(true);
    expect(canCancel("succeeded")).toBe(false);
    expect(canCancel("failed")).toBe(false);
  });

  it("allows retry for every backend-retryable status", () => {
    for (const status of ["failed", "canceled", "interrupted", "partial"] as const) {
      expect(canRetry(status)).toBe(true);
    }
    for (const status of ["pending", "running", "succeeded"] as const) {
      expect(canRetry(status)).toBe(false);
    }
  });

  it("finds a plan id on the task or in its result", () => {
    expect(planIdForTask({ plan_id: 4, result: null })).toBe(4);
    expect(planIdForTask({ plan_id: null, result: { plan_id: 9 } })).toBe(9);
    expect(planIdForTask({ plan_id: null, result: null })).toBeNull();
  });
});

describe("progress and duration", () => {
  it("clamps progress to an integer percent", () => {
    expect(progressPercent(-1)).toBe(0);
    expect(progressPercent(0.726)).toBe(73);
    expect(progressPercent(2)).toBe(100);
  });

  it("formats durations in seconds, minutes and hours", () => {
    expect(durationText(5_000)).toEqual({ key: "duration.seconds", seconds: 5 });
    expect(durationText(65_000)).toEqual({ key: "duration.minutes", minutes: 1, seconds: 5 });
    expect(durationText(3_660_000)).toEqual({ key: "duration.hours", hours: 1, minutes: 1 });
  });

  it("uses the finish time when finished and now while running", () => {
    expect(
      activeDurationMs({
        status: "succeeded",
        started_at_ms: 1_000,
        finished_at_ms: 6_000,
        created_at_ms: 0,
      }),
    ).toBe(5_000);
    expect(
      activeDurationMs(
        { status: "running", started_at_ms: 1_000, finished_at_ms: null, created_at_ms: 0 },
        8_000,
      ),
    ).toBe(7_000);
    expect(
      activeDurationMs(
        { status: "pending", started_at_ms: null, finished_at_ms: null, created_at_ms: 2_000 },
        8_000,
      ),
    ).toBe(6_000);
  });
});

describe("task invalidation ranges", () => {
  it.each([
    [
      "scan",
      [queryKeys.libraries, queryKeys.libraryRoot, queryKeys.seriesRoot, queryKeys.tasksRoot],
    ],
    ["match", [queryKeys.seriesRoot, queryKeys.tasksRoot]],
    ["scrape", [queryKeys.seriesRoot, queryKeys.tasksRoot]],
    ["plan", [queryKeys.plansRoot, queryKeys.tasksRoot]],
    ["execute", [queryKeys.planRoot, queryKeys.plansRoot, queryKeys.tasksRoot]],
    ["undo", [queryKeys.planRoot, queryKeys.plansRoot, queryKeys.tasksRoot]],
    ["cleanup", [queryKeys.tasksRoot]],
  ] as const)("invalidates the right keys for %s", (type, expected) => {
    expect(invalidationsForTaskType(type)).toEqual(expected);
  });
});
