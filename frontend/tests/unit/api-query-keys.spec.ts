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

  it("scopes review keys under the series root", () => {
    expect(queryKeys.seriesList(3, { state: "unmatched", page: 1 })).toEqual([
      "series",
      3,
      { page: 1, state: "unmatched" },
    ]);
    expect(queryKeys.series(7)).toEqual(["series", 7]);
    expect(queryKeys.seriesFiles(7)).toEqual(["series", 7, "files"]);
    expect(queryKeys.seriesCounts(3)).toEqual(["series", "counts", 3]);
    expect(queryKeys.candidates(7, { query: "show", provider: "tmdb" })).toEqual([
      "candidates",
      7,
      { provider: "tmdb", query: "show" },
    ]);
  });

  it("uses stable keys for stage 5 settings and system queries", () => {
    expect(queryKeys.settings).toEqual(["settings"]);
    expect(queryKeys.health).toEqual(["health"]);
    expect(queryKeys.authStatus).toEqual(["auth", "status"]);
  });
});
