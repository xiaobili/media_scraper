import { describe, expect, it } from "vitest";
import {
  candidateSchema,
  mediaFileSchema,
  seriesSchema,
  seriesStateSchema,
} from "@/domain/series";

const baseSeries = {
  id: 1,
  library_id: 3,
  folder_path: "/tv/Show",
  parsed_title: "Show",
  media_type: "tv",
  match_state: "unmatched",
};

describe("series schemas", () => {
  it("fills optional metadata defaults", () => {
    const series = seriesSchema.parse(baseSeries);
    expect(series).toMatchObject({
      parsed_year: null,
      provider: null,
      provider_subject_id: null,
      confidence: null,
      locked: false,
      title: null,
      original_title: null,
      genres: [],
      studios: [],
      external_ids: {},
      seasons: [],
    });
  });

  it("parses a detail with seasons and episodes", () => {
    const series = seriesSchema.parse({
      ...baseSeries,
      seasons: [
        {
          id: 9,
          season_number: 1,
          name: "Season 1",
          episodes: [{ id: 2, season_id: 9, episode_number: 1, title: "Pilot" }],
        },
      ],
    });
    expect(series.seasons[0]!.episodes[0]).toMatchObject({
      episode_number: 1,
      title: "Pilot",
      overview: null,
    });
  });

  it("accepts every match state and rejects unknown ones", () => {
    for (const state of seriesStateSchema.options) {
      expect(seriesSchema.parse({ ...baseSeries, match_state: state }).match_state).toBe(state);
    }
    expect(() => seriesSchema.parse({ ...baseSeries, match_state: "other" })).toThrow();
  });

  it("parses a media file with missing optional fields", () => {
    expect(
      mediaFileSchema.parse({
        id: 4,
        library_id: 3,
        endpoint_id: 1,
        path: "/tv/Show/Show.S01E01.mkv",
        parent_path: "/tv/Show",
        name: "Show.S01E01.mkv",
        ext: "mkv",
        size_bytes: 10,
        mtime_ms: 1,
        parse_state: "parsed",
        index_state: "active",
      }),
    ).toMatchObject({ season_number: null, episode_start: null, parse_confidence: null });
  });

  it("parses a candidate with all confidence fields", () => {
    expect(
      candidateSchema.parse({
        provider: "tmdb",
        subject_id: "100",
        media_type: "tv",
        title: "Show",
        confidence: 0.94,
      }),
    ).toMatchObject({ original_title: null, year: null, total_episodes: null, confidence: 0.94 });
  });
});
