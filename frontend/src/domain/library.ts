import { z } from "zod";
import type { components } from "@/api/schema";
import { pathOverlaps } from "@/lib/paths";

export type LibraryCreate = components["schemas"]["LibraryCreate"];

export const mediaTypeSchema = z.enum(["tv", "anime", "movie"]);
export const providerSchema = z.enum(["tmdb", "bangumi"]);
export const fallbackChoiceSchema = z.enum(["none", "tmdb", "bangumi", "bangumi_tmdb"]);

export type MediaType = z.infer<typeof mediaTypeSchema>;
export type Provider = z.infer<typeof providerSchema>;
export type FallbackChoice = z.infer<typeof fallbackChoiceSchema>;

export const exclusionsSchema = z.looseObject({
  extensions: z.array(z.string()).optional(),
  dirs: z.array(z.string()).optional(),
  keywords: z.array(z.string()).optional(),
  globs: z.array(z.string()).optional(),
  min_size_bytes: z.number().int().nonnegative().optional(),
});

export const templatesSchema = z.looseObject({
  rename_in_place: z.record(z.string(), z.string()).optional(),
  archive: z.record(z.string(), z.string()).optional(),
});

const DEFAULT_IMAGE_WRITE_OPTIONS = {
  enabled: true,
  poster: true,
  fanart: true,
  season_poster: true,
  thumb: true,
};

export const writeOptionsSchema = z.looseObject({
  nfo: z.boolean().default(true),
  images: z
    .looseObject({
      enabled: z.boolean().default(true),
      poster: z.boolean().default(true),
      fanart: z.boolean().default(true),
      season_poster: z.boolean().default(true),
      thumb: z.boolean().default(true),
    })
    .default({ ...DEFAULT_IMAGE_WRITE_OPTIONS }),
});

export type WriteOptions = z.infer<typeof writeOptionsSchema>;

const DEFAULT_STRM_WRITE_OPTIONS = {
  nfo: true,
  poster: true,
  fanart: false,
  season_poster: false,
  thumb: false,
};

export const strmWriteOptionsSchema = z.looseObject({
  nfo: z.boolean().default(true),
  poster: z.boolean().default(true),
  fanart: z.boolean().default(false),
  season_poster: z.boolean().default(false),
  thumb: z.boolean().default(false),
});

export const libraryStrmConfigSchema = z.looseObject({
  mode: z.enum(["local_mirror", "openlist_mirror"]),
  endpoint_id: z.number().int(),
  root_path: z.string(),
  write_options: strmWriteOptionsSchema.default({ ...DEFAULT_STRM_WRITE_OPTIONS }),
  artifact_count: z.number().int().default(0),
  destination_writable: z.boolean().default(false),
});

export type StrmWriteOptions = z.infer<typeof strmWriteOptionsSchema>;
export type LibraryStrmConfig = z.infer<typeof libraryStrmConfigSchema>;

export function defaultStrmWriteOptions(): StrmWriteOptions {
  return { ...DEFAULT_STRM_WRITE_OPTIONS };
}

export function strmWriteOptionsEqual(
  a: StrmWriteOptions,
  b: StrmWriteOptions,
): boolean {
  return (
    a.nfo === b.nfo &&
    a.poster === b.poster &&
    a.fanart === b.fanart &&
    a.season_poster === b.season_poster &&
    a.thumb === b.thumb
  );
}

export function defaultWriteOptions(): WriteOptions {
  return { nfo: true, images: { ...DEFAULT_IMAGE_WRITE_OPTIONS } };
}

export function writeOptionsEqual(a: WriteOptions, b: WriteOptions): boolean {
  return (
    a.nfo === b.nfo &&
    a.images.enabled === b.images.enabled &&
    a.images.poster === b.images.poster &&
    a.images.fanart === b.images.fanart &&
    a.images.season_poster === b.images.season_poster &&
    a.images.thumb === b.images.thumb
  );
}

const EMPTY_STATS = {
  series: 0,
  episodes: 0,
  unrecognized: 0,
  review_pending: 0,
  missing_files: 0,
};

export const libraryStatsSchema = z.looseObject({
  series: z.number().int().default(0),
  episodes: z.number().int().default(0),
  unrecognized: z.number().int().default(0),
  review_pending: z.number().int().default(0),
  missing_files: z.number().int().default(0),
});

export const librarySchema = z.looseObject({
  id: z.number().int(),
  name: z.string(),
  endpoint_id: z.number().int(),
  root_path: z.string(),
  media_type: mediaTypeSchema,
  default_provider: providerSchema.nullable(),
  provider_fallback: z.array(providerSchema),
  language: z.string(),
  exclusions: exclusionsSchema,
  templates: templatesSchema,
  execution_concurrency: z.number().int().min(1).max(16).default(4),
  write_options: writeOptionsSchema.default(defaultWriteOptions()),
  strm: libraryStrmConfigSchema.nullish(),
  scan_schedule: z.string().nullable(),
  auto_execute: z.boolean(),
  writable: z.boolean(),
  effective_writable: z.boolean().default(false),
  read_only_reason: z.string().nullable().default(null),
  stats: libraryStatsSchema.default(EMPTY_STATS),
  last_scan_at_ms: z.number().int().nullable(),
  created_at_ms: z.number().int(),
  updated_at_ms: z.number().int(),
});

export type Library = z.infer<typeof librarySchema>;
export type LibraryStats = z.infer<typeof libraryStatsSchema>;

function hasIllegalPathCharacters(value: string): boolean {
  return value.includes("..") || value.includes("\\") || value.includes("\0");
}

export const libraryFormSchema = z.object({
  name: z.string().trim().min(1, "validation.nameRequired").max(128, "validation.nameTooLong"),
  media_type: mediaTypeSchema,
  endpoint_id: z.coerce.number().int().positive("validation.endpointRequired"),
  root_path: z
    .string()
    .min(1, "validation.pathRequired")
    .refine((value) => value.startsWith("/"), "validation.pathAbsolute")
    .refine((value) => !hasIllegalPathCharacters(value), "validation.pathIllegal"),
  default_provider: providerSchema.nullable(),
  provider_fallback: z.array(providerSchema),
  language: z.string().trim().min(1, "validation.languageRequired"),
  auto_execute: z.boolean(),
});

export type LibraryForm = z.infer<typeof libraryFormSchema>;

export function defaultProviderFor(mediaType: MediaType): Provider {
  return mediaType === "anime" ? "bangumi" : "tmdb";
}

export function defaultFallbackFor(mediaType: MediaType): Provider[] {
  return mediaType === "anime" ? ["bangumi", "tmdb"] : [];
}

export function fallbackFromChoice(choice: FallbackChoice): Provider[] {
  switch (choice) {
    case "none":
      return [];
    case "tmdb":
      return ["tmdb"];
    case "bangumi":
      return ["bangumi"];
    case "bangumi_tmdb":
      return ["bangumi", "tmdb"];
  }
}

export function choiceFromFallback(fallback: Provider[]): FallbackChoice {
  const hasBangumi = fallback.includes("bangumi");
  const hasTmdb = fallback.includes("tmdb");
  if (hasBangumi && hasTmdb) return "bangumi_tmdb";
  if (hasBangumi) return "bangumi";
  if (hasTmdb) return "tmdb";
  return "none";
}

export function toLibraryCreate(values: LibraryForm): LibraryCreate {
  return {
    name: values.name.trim(),
    endpoint_id: values.endpoint_id,
    root_path: values.root_path,
    media_type: values.media_type,
    default_provider: values.default_provider,
    provider_fallback: values.provider_fallback,
    language: values.language,
    execution_concurrency: 4,
    auto_execute: values.auto_execute,
  };
}

export function findRootConflicts(
  rootPath: string,
  endpointId: number,
  libraries: Library[],
  excludeId?: number,
): Library[] {
  return libraries.filter(
    (library) =>
      library.endpoint_id === endpointId &&
      library.id !== excludeId &&
      pathOverlaps(library.root_path, rootPath),
  );
}
