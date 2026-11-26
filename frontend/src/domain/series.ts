import { z } from "zod";
import { mediaTypeSchema, providerSchema } from "@/domain/library";
import { pagedSchema } from "@/domain/page";

export const seriesStateSchema = z.enum([
  "unmatched",
  "low_confidence",
  "matched",
  "locked",
  "ignored",
]);

export const SERIES_STATES = seriesStateSchema.options;

export type SeriesState = z.infer<typeof seriesStateSchema>;

export const episodeSchema = z.looseObject({
  id: z.number().int(),
  season_id: z.number().int(),
  episode_number: z.number().int(),
  title: z.string().nullable().default(null),
  overview: z.string().nullable().default(null),
  air_date: z.string().nullable().default(null),
  runtime_minutes: z.number().int().nullable().default(null),
  still_url: z.string().nullable().default(null),
  rating: z.number().nullable().default(null),
});

export const seasonSchema = z.looseObject({
  id: z.number().int(),
  season_number: z.number().int(),
  name: z.string().nullable().default(null),
  overview: z.string().nullable().default(null),
  air_date: z.string().nullable().default(null),
  poster_url: z.string().nullable().default(null),
  episode_count: z.number().int().nullable().default(null),
  episodes: z.array(episodeSchema).default([]),
});

export const seriesSchema = z.looseObject({
  id: z.number().int(),
  library_id: z.number().int(),
  folder_path: z.string(),
  parsed_title: z.string(),
  parsed_year: z.number().int().nullable().default(null),
  media_type: mediaTypeSchema,
  provider: providerSchema.nullable().default(null),
  provider_subject_id: z.string().nullable().default(null),
  match_state: seriesStateSchema,
  confidence: z.number().nullable().default(null),
  locked: z.boolean().default(false),
  title: z.string().nullable().default(null),
  original_title: z.string().nullable().default(null),
  overview: z.string().nullable().default(null),
  premiered_date: z.string().nullable().default(null),
  status: z.string().nullable().default(null),
  rating: z.number().nullable().default(null),
  votes: z.number().int().nullable().default(null),
  genres: z.array(z.string()).default([]),
  studios: z.array(z.string()).default([]),
  external_ids: z.record(z.string(), z.unknown()).default({}),
  poster_url: z.string().nullable().default(null),
  fanart_url: z.string().nullable().default(null),
  total_seasons: z.number().int().nullable().default(null),
  total_episodes: z.number().int().nullable().default(null),
  last_scraped_at_ms: z.number().int().nullable().default(null),
  seasons: z.array(seasonSchema).default([]),
});

export const mediaFileSchema = z.looseObject({
  id: z.number().int(),
  series_id: z.number().int().nullable().default(null),
  library_id: z.number().int(),
  endpoint_id: z.number().int(),
  path: z.string(),
  parent_path: z.string(),
  name: z.string(),
  ext: z.string(),
  size_bytes: z.number().int(),
  mtime_ms: z.number().int(),
  season_number: z.number().int().nullable().default(null),
  episode_start: z.number().int().nullable().default(null),
  episode_end: z.number().int().nullable().default(null),
  episode_title_hint: z.string().nullable().default(null),
  quality: z.string().nullable().default(null),
  source_tag: z.string().nullable().default(null),
  video_codec: z.string().nullable().default(null),
  audio_codec: z.string().nullable().default(null),
  release_group: z.string().nullable().default(null),
  subtitle_language: z.string().nullable().default(null),
  version: z.number().int().nullable().default(null),
  parse_state: z.string(),
  parse_confidence: z.number().nullable().default(null),
  index_state: z.string(),
});

export const candidateSchema = z.looseObject({
  provider: providerSchema,
  subject_id: z.string(),
  media_type: mediaTypeSchema,
  title: z.string(),
  original_title: z.string().nullable().default(null),
  year: z.number().int().nullable().default(null),
  poster_url: z.string().nullable().default(null),
  overview: z.string().nullable().default(null),
  total_episodes: z.number().int().nullable().default(null),
  popularity: z.number().nullable().default(null),
  vote_average: z.number().nullable().default(null),
  confidence: z.number(),
});

export const seriesPageSchema = pagedSchema(seriesSchema);

export type Episode = z.infer<typeof episodeSchema>;
export type Season = z.infer<typeof seasonSchema>;
export type Series = z.infer<typeof seriesSchema>;
export type MediaFile = z.infer<typeof mediaFileSchema>;
export type Candidate = z.infer<typeof candidateSchema>;
