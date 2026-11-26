import type { MediaType } from "@/domain/library";

export type TemplateMode = "rename_in_place" | "archive";

export interface TemplateContext {
  title: string;
  originalTitle?: string | null;
  year?: number | null;
  season?: number | null;
  episode?: number | null;
  episodeEnd?: number | null;
  episodeTitle?: string | null;
  quality?: string | null;
  source?: string | null;
  group?: string | null;
  ext?: string;
}

export const TEMPLATE_VARIABLES = [
  "title",
  "original_title",
  "year",
  "season",
  "episode",
  "episode_end",
  "episode_title",
  "quality",
  "source",
  "group",
  "ext",
] as const;

export const DEFAULT_TEMPLATES: Record<TemplateMode, Record<MediaType, string>> = {
  rename_in_place: {
    tv: "{title} - S{season:02}E{episode:02} - {episode_title}{ext}",
    anime: "{title} - S{season:02}E{episode:02} - {episode_title}{ext}",
    movie: "{title} ({year}){ext}",
  },
  archive: {
    tv: "{title} ({year})/Season {season:02}/{title} - S{season:02}E{episode:02} - {episode_title}{ext}",
    anime:
      "{title} ({year})/Season {season:02}/{title} - S{season:02}E{episode:02} - {episode_title}{ext}",
    movie: "{title} ({year})/{title} ({year}){ext}",
  },
};

export const MULTI_EPISODE_TEMPLATES: Record<TemplateMode, string> = {
  rename_in_place:
    "{title} - S{season:02}E{episode:02}-E{episode_end:02} - {episode_title}{ext}",
  archive:
    "{title} ({year})/Season {season:02}/{title} - S{season:02}E{episode:02}-E{episode_end:02} - {episode_title}{ext}",
};

const PLACEHOLDER_RE = /\{([a-z_]+)(?::(\d+))?\}/g;
const ILLEGAL_RE = /[\\:*?"<>|]/g;
const SPACE_RE = /\s+/g;
const MAX_SEGMENT_BYTES = 255;

function lookup(
  templates: Record<string, unknown>,
  mode: TemplateMode,
  key: string,
  fallback: string,
): string {
  const modeValue = templates[mode];
  if (modeValue && typeof modeValue === "object") {
    const value = (modeValue as Record<string, unknown>)[key];
    if (typeof value === "string" && value.trim()) return value;
  }
  return fallback;
}

export function chooseTemplate(
  templates: Record<string, unknown>,
  mode: TemplateMode,
  mediaType: MediaType,
  multiEpisode: boolean,
): string {
  if (mediaType === "movie") {
    return lookup(templates, mode, "movie", DEFAULT_TEMPLATES[mode].movie);
  }
  if (multiEpisode) {
    return lookup(templates, mode, mediaType, MULTI_EPISODE_TEMPLATES[mode]);
  }
  return lookup(templates, mode, mediaType, DEFAULT_TEMPLATES[mode][mediaType]);
}

function numberValue(value: number | null | undefined): string {
  return value === null || value === undefined ? "" : String(value);
}

export function renderTemplate(template: string, context: TemplateContext): string {
  const values: Record<string, string> = {
    title: context.title,
    original_title: context.originalTitle ?? "",
    year: numberValue(context.year),
    season: numberValue(context.season),
    episode: numberValue(context.episode),
    episode_end: numberValue(context.episodeEnd),
    episode_title: context.episodeTitle ?? "",
    quality: context.quality ?? "",
    source: context.source ?? "",
    group: context.group ?? "",
    ext: context.ext ?? "",
  };

  const rendered = template.replace(
    PLACEHOLDER_RE,
    (_match: string, key: string, width: string | undefined) => {
      let value = values[key];
      if (value === undefined) return "";
      if (key !== "ext") {
        value = value.split("/").join(" ").split("\\").join(" ");
      }
      if (width && /^\d+$/.test(value)) {
        return value.padStart(Number(width), "0");
      }
      return value;
    },
  );

  return sanitizePath(cleanup(rendered));
}

function cleanup(value: string): string {
  let text = value.replace(SPACE_RE, " ");
  text = text.replace(/\s*-\s*-\s*/g, " - ");
  text = text.replace(/\s+-\s+(?=\.)/g, "");
  text = text.replace(/\s*-\s*$/g, "");
  text = text.replace(/^\s*-\s*/g, "");
  text = text.replace(/\(\s*\)/g, "");
  text = text.replace(/\[\s*\]/g, "");
  text = text.replace(/\s+\./g, ".");
  text = text.replace(/\s*\/\s*/g, "/");
  text = text.replace(/\/{2,}/g, "/");
  text = text.replace(SPACE_RE, " ");
  return text.replace(/^[ /]+|[ /]+$/g, "");
}

function sanitizePath(value: string): string {
  const segments: string[] = [];
  for (const segment of value.split("/")) {
    const cleaned = segment
      .replace(ILLEGAL_RE, " ")
      .replace(/\s+\./g, ".")
      .replace(SPACE_RE, " ")
      .replace(/^[ .]+|[ .]+$/g, "");
    if (cleaned) segments.push(truncateUtf8(cleaned, MAX_SEGMENT_BYTES));
  }
  return segments.join("/");
}

const utf8Decoder = new TextDecoder("utf-8", { fatal: true });

export function truncateUtf8(value: string, maxBytes: number): string {
  const encoded = new TextEncoder().encode(value);
  if (encoded.length <= maxBytes) return value;
  let end = maxBytes;
  while (end > 0) {
    try {
      return utf8Decoder.decode(encoded.subarray(0, end));
    } catch {
      end -= 1;
    }
  }
  return "";
}

export function findUnknownVariables(template: string): string[] {
  const allowed = new Set<string>(TEMPLATE_VARIABLES);
  const found = new Set<string>();
  const pattern = new RegExp(PLACEHOLDER_RE.source, "g");
  for (const match of template.matchAll(pattern)) {
    const key = match[1];
    if (key && !allowed.has(key)) found.add(key);
  }
  return [...found].sort();
}
