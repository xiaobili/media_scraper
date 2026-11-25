import { describe, expect, it } from "vitest";
import {
  choiceFromFallback,
  defaultFallbackFor,
  defaultProviderFor,
  fallbackFromChoice,
  findRootConflicts,
  librarySchema,
  type Library,
} from "@/domain/library";

const library: Library = {
  id: 1,
  name: "剧集库",
  endpoint_id: 1,
  root_path: "/media/tv",
  media_type: "tv",
  default_provider: "tmdb",
  provider_fallback: [],
  language: "zh-CN",
  exclusions: {},
  templates: {},
  scan_schedule: null,
  auto_execute: false,
  writable: true,
  effective_writable: true,
  read_only_reason: null,
  stats: { series: 0, episodes: 0, unrecognized: 0, review_pending: 0, missing_files: 0 },
  last_scan_at_ms: null,
  created_at_ms: 1,
  updated_at_ms: 1,
};

describe("library schema", () => {
  it("parses a valid library and defaults missing stats", () => {
    const withoutStats: Record<string, unknown> = { ...library };
    delete withoutStats.stats;
    expect(librarySchema.parse(withoutStats).stats).toEqual({
      series: 0,
      episodes: 0,
      unrecognized: 0,
      review_pending: 0,
      missing_files: 0,
    });
  });
});

describe("provider defaults", () => {
  it("uses Bangumi for anime and TMDB elsewhere", () => {
    expect(defaultProviderFor("anime")).toBe("bangumi");
    expect(defaultProviderFor("tv")).toBe("tmdb");
    expect(defaultProviderFor("movie")).toBe("tmdb");
    expect(defaultFallbackFor("anime")).toEqual(["bangumi", "tmdb"]);
    expect(defaultFallbackFor("tv")).toEqual([]);
  });

  it("maps fallback choices both ways", () => {
    expect(fallbackFromChoice("bangumi_tmdb")).toEqual(["bangumi", "tmdb"]);
    expect(fallbackFromChoice("none")).toEqual([]);
    expect(choiceFromFallback(["bangumi", "tmdb"])).toBe("bangumi_tmdb");
    expect(choiceFromFallback([])).toBe("none");
  });
});

describe("root conflicts", () => {
  it("finds ancestor, descendant and equal roots on the same endpoint", () => {
    const libraries = [library, { ...library, id: 2, root_path: "/media/tv2" }];
    expect(findRootConflicts("/media/tv/season", 1, libraries).map((item) => item.id)).toEqual([1]);
    expect(findRootConflicts("/media", 1, libraries).map((item) => item.id)).toEqual([1, 2]);
    expect(findRootConflicts("/media/tv2", 1, libraries).map((item) => item.id)).toEqual([2]);
  });

  it("ignores other endpoints and the edited library", () => {
    expect(findRootConflicts("/media/tv", 2, [library])).toEqual([]);
    expect(findRootConflicts("/media/tv", 1, [library], 1)).toEqual([]);
  });
});
