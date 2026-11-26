import { describe, expect, it } from "vitest";
import { changePlanFilters, parsePlanFilters, planFilterQuery } from "@/lib/plan-filters";

describe("plan list filters", () => {
  it("parses known values and defaults", () => {
    expect(parsePlanFilters({})).toEqual({ page: 1, page_size: 50 });
    expect(
      parsePlanFilters({ library_id: "3", status: "partial", page: "2", page_size: "100" }),
    ).toEqual({ library_id: 3, status: "partial", page: 2, page_size: 100 });
  });

  it("drops invalid status, library and page sizes", () => {
    expect(
      parsePlanFilters({ status: "nope", library_id: "x", page: "0", page_size: "7" }),
    ).toEqual({
      page: 1,
      page_size: 50,
    });
  });

  it("serializes only non-default values", () => {
    expect(planFilterQuery({ page: 1, page_size: 50 })).toEqual({});
    expect(planFilterQuery({ library_id: 3, status: "draft", page: 2, page_size: 100 })).toEqual({
      library_id: 3,
      status: "draft",
      page: 2,
      page_size: 100,
    });
  });

  it("resets page when library or status changes", () => {
    expect(
      changePlanFilters(
        { library_id: 3, status: "draft", page: 4, page_size: 50 },
        { status: "partial" },
      ),
    ).toMatchObject({ status: "partial", page: 1 });
    expect(
      changePlanFilters({ library_id: 3, page: 4, page_size: 50 }, { library_id: 4 }),
    ).toMatchObject({ library_id: 4, page: 1 });
  });
});
