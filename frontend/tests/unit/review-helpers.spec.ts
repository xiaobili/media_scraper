import { describe, expect, it } from "vitest";
import type { Series } from "@/domain/series";
import {
  episodeCode,
  isEditableTarget,
  nextSeriesId,
  seriesDisplayTitle,
  sortSeriesForReview,
} from "@/lib/review";

function series(
  input: Partial<Series> & {
    id: number;
    match_state: Series["match_state"];
    parsed_title: string;
  },
): Series {
  return {
    library_id: 1,
    folder_path: "/tv/x",
    parsed_year: null,
    media_type: "tv",
    provider: null,
    provider_subject_id: null,
    confidence: null,
    locked: false,
    title: null,
    original_title: null,
    overview: null,
    premiered_date: null,
    status: null,
    rating: null,
    votes: null,
    genres: [],
    studios: [],
    external_ids: {},
    poster_url: null,
    fanart_url: null,
    total_seasons: null,
    total_episodes: null,
    last_scraped_at_ms: null,
    seasons: [],
    ...input,
  };
}

describe("review helpers", () => {
  it("sorts low confidence ascending and the rest by title", () => {
    const sorted = sortSeriesForReview([
      series({ id: 1, match_state: "low_confidence", parsed_title: "B", confidence: 0.81 }),
      series({ id: 2, match_state: "matched", parsed_title: "C", confidence: 0.9 }),
      series({ id: 3, match_state: "low_confidence", parsed_title: "A", confidence: 0.62 }),
      series({ id: 4, match_state: "matched", parsed_title: "A", confidence: 0.9 }),
    ]);
    expect(sorted.map((item) => item.id)).toEqual([3, 1, 4, 2]);
  });

  it("prefers the matched title and falls back to the parsed title", () => {
    expect(
      seriesDisplayTitle(
        series({ id: 1, match_state: "matched", parsed_title: "Show", title: "剧名" }),
      ),
    ).toBe("剧名");
    expect(
      seriesDisplayTitle(series({ id: 1, match_state: "unmatched", parsed_title: "Show" })),
    ).toBe("Show");
  });

  it("formats single and multi episode codes", () => {
    expect(episodeCode(1, 2)).toBe("S01E02");
    expect(episodeCode(1, 2, 4)).toBe("S01E02-E04");
  });

  it("moves selection without wrapping", () => {
    expect(nextSeriesId([1, 2, 3], 1, 1)).toBe(2);
    expect(nextSeriesId([1, 2, 3], 3, 1)).toBe(3);
    expect(nextSeriesId([1, 2, 3], null, 1)).toBe(1);
    expect(nextSeriesId([], null, 1)).toBeNull();
  });

  it("detects editable targets", () => {
    expect(isEditableTarget(document.createElement("input"))).toBe(true);
    expect(isEditableTarget(document.createElement("select"))).toBe(true);
    expect(isEditableTarget(document.createElement("textarea"))).toBe(true);
    expect(isEditableTarget(document.createElement("button"))).toBe(false);
  });
});
