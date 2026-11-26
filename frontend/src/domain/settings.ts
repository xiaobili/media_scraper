import { z } from "zod";

export const tmdbSettingsSchema = z.looseObject({
  api_key_configured: z.boolean(),
  bearer_token_configured: z.boolean(),
  base_url: z.string(),
  language: z.string(),
  fallback_language: z.string(),
});

export const bangumiSettingsSchema = z.looseObject({
  access_token_configured: z.boolean(),
  user_agent: z.string(),
  base_url: z.string(),
});

export const proxySettingsSchema = z.looseObject({
  http_proxy_configured: z.boolean(),
  no_proxy: z.string(),
});

export const settingsSchema = z.looseObject({
  tmdb: tmdbSettingsSchema,
  bangumi: bangumiSettingsSchema,
  proxy: proxySettingsSchema,
});

export type TmdbSettings = z.infer<typeof tmdbSettingsSchema>;
export type BangumiSettings = z.infer<typeof bangumiSettingsSchema>;
export type ProxySettings = z.infer<typeof proxySettingsSchema>;
export type Settings = z.infer<typeof settingsSchema>;
