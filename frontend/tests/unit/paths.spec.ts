import { describe, expect, it } from "vitest";
import { normalizePosixPath, pathOverlaps } from "@/lib/paths";

describe("paths", () => {
  it("normalizes dot segments and trailing slashes", () => {
    expect(normalizePosixPath("/media/tv/")).toBe("/media/tv");
    expect(normalizePosixPath("/media/./tv")).toBe("/media/tv");
    expect(normalizePosixPath("/")).toBe("/");
  });

  it("rejects parent traversal, backslashes and relative paths", () => {
    expect(() => normalizePosixPath("/media/tv/../movies")).toThrow();
    expect(() => normalizePosixPath("/media\\tv")).toThrow();
    expect(() => normalizePosixPath("media/tv")).toThrow();
  });

  it.each([
    ["/media/tv", "/media/tv/season", true],
    ["/media/tv/season", "/media/tv", true],
    ["/media/tv", "/media/tv", true],
    ["/media/tv", "/media/tv2", false],
    ["/", "/media", true],
  ])("%s overlaps %s -> %s", (a, b, expected) => {
    expect(pathOverlaps(a, b)).toBe(expected);
  });
});
