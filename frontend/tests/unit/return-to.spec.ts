import { describe, expect, it } from "vitest";
import { safeReturnTo } from "@/router/return-to";

describe("safeReturnTo", () => {
  it("accepts same-origin absolute paths with query strings", () => {
    expect(safeReturnTo("/libraries/2?tab=series")).toBe("/libraries/2?tab=series");
    expect(safeReturnTo("/?tab=x")).toBe("/?tab=x");
  });

  it.each([
    "https://evil.example",
    "//evil.example",
    "/\\evil.example",
    "javascript:alert(1)",
    "",
    "libraries",
    "/login",
    "/setup",
    "/unavailable",
    null,
    ["/libraries"],
  ])("rejects %j", (value) => {
    expect(safeReturnTo(value)).toBe("/");
  });

  it("uses the provided fallback", () => {
    expect(safeReturnTo("https://evil.example", "/dashboard")).toBe("/dashboard");
  });
});
