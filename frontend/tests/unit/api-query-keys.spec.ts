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
});
