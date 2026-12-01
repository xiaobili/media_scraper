import { describe, expect, it } from "vitest";
import type { PlanDetail } from "@/domain/plan";
import { planKpi } from "@/lib/plan";

function item(id: number, action: "rename" | "archive", status: string): never {
  return { id, action, status } as never;
}

describe("planKpi", () => {
  it("derives apply plan counts from the summary and item statuses", () => {
    const plan = {
      kind: "apply",
      summary: { items: 128, rename: 1, archive: 2 },
      items: [
        ...Array.from({ length: 120 }, (_, index) => item(index, "archive", "succeeded")),
        ...Array.from({ length: 5 }, (_, index) => item(120 + index, "archive", "skipped")),
        ...Array.from({ length: 3 }, (_, index) => item(125 + index, "rename", "failed")),
      ],
    } as never as PlanDetail;

    expect(planKpi(plan)).toEqual({
      total: 128,
      rename: 1,
      archive: 2,
      failed: 3,
      completed: 120,
      skipped: 5,
      undone: 0,
      pending: 0,
      strmCreate: 0,
      strmUpdate: 0,
      strmDelete: 0,
      conflicts: 0,
    });
  });

  it("derives strm plan counts from the summary", () => {
    const plan = {
      kind: "strm",
      summary: {
        items: 2,
        strm_create: 1,
        strm_update: 2,
        strm_delete: 3,
        conflicts: 4,
      },
      items: [],
    } as never as PlanDetail;

    expect(planKpi(plan)).toMatchObject({
      total: 2,
      strmCreate: 1,
      strmUpdate: 2,
      strmDelete: 3,
      conflicts: 4,
    });
  });

  it("derives undo plan counts without counting undone as completed", () => {
    const plan = {
      kind: "undo",
      summary: { items: 4 },
      items: [
        item(1, "archive", "undone"),
        item(2, "archive", "undone"),
        item(3, "archive", "undone"),
        item(4, "archive", "pending"),
      ],
    } as never as PlanDetail;

    expect(planKpi(plan)).toMatchObject({
      total: 4,
      completed: 0,
      undone: 3,
      pending: 1,
    });
  });
});
