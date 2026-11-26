import { describe, expect, it } from "vitest";
import {
  changeReviewFilters,
  parseReviewFilters,
  reviewFilterQuery,
} from "@/lib/review-filters";

describe("review filters", () => {
  it("defaults to unmatched, page 1 and page size 50", () => {
    expect(parseReviewFilters({})).toEqual({
      state: "unmatched",
      page: 1,
      page_size: 50,
    });
  });

  it("restores every valid URL value", () => {
    expect(
      parseReviewFilters({
        state: "low_confidence",
        q: " show ",
        series: "7",
        page: "2",
        page_size: "100",
      }),
    ).toEqual({
      state: "low_confidence",
      q: "show",
      series: 7,
      page: 2,
      page_size: 100,
    });
  });

  it("falls back on invalid values", () => {
    expect(
      parseReviewFilters({
        state: "unknown",
        series: "-1",
        page: "0",
        page_size: "999",
      }),
    ).toEqual({ state: "unmatched", page: 1, page_size: 50 });
  });

  it("serializes defaults and optional values", () => {
    expect(
      reviewFilterQuery({ state: "matched", q: "show", series: 7, page: 2, page_size: 100 }),
    ).toEqual({ state: "matched", q: "show", series: 7, page: 2, page_size: 100 });
    expect(reviewFilterQuery({ state: "locked", page: 1, page_size: 50 })).toEqual({
      state: "locked",
      page: 1,
      page_size: 50,
    });
  });

  it("resets page and selection when state or query changes", () => {
    const current = { state: "unmatched" as const, q: "show", series: 7, page: 3, page_size: 50 };
    expect(changeReviewFilters(current, { state: "locked" })).toEqual({
      state: "locked",
      q: "show",
      page: 1,
      page_size: 50,
    });
    expect(changeReviewFilters(current, { q: "" })).toEqual({
      state: "unmatched",
      page: 1,
      page_size: 50,
    });
    expect(changeReviewFilters(current, { page: 4 })).toEqual({
      ...current,
      page: 4,
    });
  });
});
