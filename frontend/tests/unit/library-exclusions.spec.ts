import { describe, expect, it } from "vitest";
import {
  DEFAULT_EXCLUSIONS,
  exclusionsFromLibrary,
  exclusionsPatch,
  sameExclusions,
} from "@/lib/library-exclusions";

describe("library exclusions", () => {
  it("uses backend defaults for empty exclusions", () => {
    expect(exclusionsFromLibrary({})).toEqual(DEFAULT_EXCLUSIONS);
  });

  it("keeps custom values and converts bytes to MB", () => {
    expect(
      exclusionsFromLibrary({ extensions: [".mkv"], min_size_bytes: 10 * 1024 * 1024 }),
    ).toEqual({
      ...DEFAULT_EXCLUSIONS,
      extensions: [".mkv"],
      minSizeMb: 10,
    });
  });

  it("omits defaults and empty lists from the patch", () => {
    expect(exclusionsPatch(DEFAULT_EXCLUSIONS)).toEqual({});
    expect(exclusionsPatch({ ...DEFAULT_EXCLUSIONS, dirs: [] })).toEqual({});
    expect(exclusionsPatch({ ...DEFAULT_EXCLUSIONS, globs: ["*.part"], minSizeMb: 10 })).toEqual({
      globs: ["*.part"],
      min_size_bytes: 10 * 1024 * 1024,
    });
  });

  it("compares forms", () => {
    expect(sameExclusions(DEFAULT_EXCLUSIONS, { ...DEFAULT_EXCLUSIONS })).toBe(true);
    expect(sameExclusions(DEFAULT_EXCLUSIONS, { ...DEFAULT_EXCLUSIONS, dirs: [] })).toBe(false);
  });
});
