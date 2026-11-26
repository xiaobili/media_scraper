import { describe, expect, it } from "vitest";
import { parseTaskFilters, taskFilterQuery } from "@/lib/task-filters";

describe("task filters", () => {
  it("parses and validates URL state", () => {
    expect(
      parseTaskFilters({
        status: "failed",
        type: "scan",
        library_id: "3",
        page: "2",
        page_size: "100",
      }),
    ).toEqual({ status: "failed", type: "scan", library_id: 3, page: 2, page_size: 100 });
  });

  it("falls back for invalid values", () => {
    expect(
      parseTaskFilters({
        status: "nope",
        type: "nope",
        library_id: "-1",
        page: "0",
        page_size: "999",
      }),
    ).toEqual({ page: 1, page_size: 50 });
  });

  it("omits defaults and keeps non-default page state", () => {
    expect(taskFilterQuery({ page: 1, page_size: 50 })).toEqual({});
    expect(taskFilterQuery({ status: "failed", page: 2, page_size: 100 })).toEqual({
      status: "failed",
      page: 2,
      page_size: 100,
    });
  });
});
