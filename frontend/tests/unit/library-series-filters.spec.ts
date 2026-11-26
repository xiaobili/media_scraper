import { describe, expect, it } from "vitest";
import {
  librarySeriesQuery,
  parseLibrarySeriesFilters,
} from "@/lib/library-series-filters";

describe("library series filters", () => {
  it("fills safe defaults for invalid input", () => {
    expect(
      parseLibrarySeriesFilters({
        state: "nope",
        page: "0",
        page_size: "77",
        series: "-1",
        q: 42,
      }),
    ).toEqual({ state: "all", q: "", page: 1, page_size: 50, series: null });
  });

  it("parses every supported field", () => {
    expect(
      parseLibrarySeriesFilters({
        state: "locked",
        q: " Show ",
        page: "3",
        page_size: "200",
        series: "12",
      }),
    ).toEqual({ state: "locked", q: "Show", page: 3, page_size: 200, series: 12 });
  });

  it("serializes only non-default values", () => {
    expect(
      librarySeriesQuery({
        state: "all",
        q: "",
        page: 1,
        page_size: 50,
        series: null,
      }),
    ).toEqual({});
    expect(
      librarySeriesQuery({
        state: "low_confidence",
        q: "show",
        page: 2,
        page_size: 100,
        series: 9,
      }),
    ).toEqual({ state: "low_confidence", q: "show", page: 2, page_size: 100, series: 9 });
  });
});
