import { describe, expect, it } from "vitest";
import { queryKeys } from "@/api/query-keys";

describe("query keys", () => {
  it("uses stable keys for stage 1 queries", () => {
    expect(queryKeys.sources).toEqual(["sources"]);
    expect(queryKeys.libraries).toEqual(["libraries"]);
    expect(queryKeys.library(2)).toEqual(["library", 2]);
    expect(queryKeys.recentTasks(3)).toEqual(["tasks", { library_id: 3, page_size: 5 }]);
    expect(queryKeys.recentPlans(3)).toEqual(["plans", { library_id: 3, page_size: 3 }]);
  });

  it("uses stable keys for stage 2 task and plan queries", () => {
    expect(queryKeys.tasksRoot).toEqual(["tasks"]);
    expect(queryKeys.tasks({ page_size: 100, status: "running" })).toEqual([
      "tasks",
      { status: "running", page_size: 100 },
    ]);
    expect(queryKeys.tasks({ status: "running", page_size: 100 })).toEqual(
      queryKeys.tasks({ page_size: 100, status: "running" }),
    );
    expect(queryKeys.task(7)).toEqual(["task", 7]);
    expect(queryKeys.taskLogs(7)).toEqual(["taskLogs", 7]);
    expect(queryKeys.plansRoot).toEqual(["plans"]);
    expect(queryKeys.plans({ status: "draft", page_size: 5 })).toEqual([
      "plans",
      { status: "draft", page_size: 5 },
    ]);
    expect(queryKeys.planRoot).toEqual(["plan"]);
    expect(queryKeys.seriesRoot).toEqual(["series"]);
  });
});
