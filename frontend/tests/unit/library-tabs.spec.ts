import { describe, expect, it } from "vitest";
import { parseLibraryTab, tabQuery } from "@/lib/library-tabs";

describe("library tabs", () => {
  it("defaults to overview and rejects unknown values", () => {
    expect(parseLibraryTab(undefined)).toBe("overview");
    expect(parseLibraryTab("nope")).toBe("overview");
    expect(parseLibraryTab(["series"])).toBe("overview");
  });

  it("accepts every declared tab", () => {
    for (const tab of ["overview", "series", "exclusions", "templates", "plans", "danger"]) {
      expect(parseLibraryTab(tab)).toBe(tab);
    }
  });

  it("removes the tab parameter for overview and preserves the rest", () => {
    expect(tabQuery({ tab: "series", series: "3" }, "overview")).toEqual({ series: "3" });
    expect(tabQuery({ page: "2" }, "series")).toEqual({ page: "2", tab: "series" });
  });
});
