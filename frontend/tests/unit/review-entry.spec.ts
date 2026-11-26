import { afterEach, describe, expect, it, vi } from "vitest";
import {
  readLastReviewLibrary,
  rememberReviewLibrary,
  resolveReviewEntry,
} from "@/lib/review-entry";
import type { Library } from "@/domain/library";

const library = { id: 3 } as Library;

afterEach(() => localStorage.clear());

describe("review entry", () => {
  it("remembers and reads the last reviewed library", () => {
    expect(readLastReviewLibrary()).toBeNull();
    rememberReviewLibrary(3);
    expect(readLastReviewLibrary()).toBe(3);
  });

  it("resolves only when the remembered library still exists", () => {
    expect(resolveReviewEntry([library], 3)).toBe(3);
    expect(resolveReviewEntry([library], 4)).toBeNull();
    expect(resolveReviewEntry([library], null)).toBeNull();
  });
});
