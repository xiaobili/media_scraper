import type { SettingsUpdate } from "@/api/settings";
import type { Settings } from "@/domain/settings";

export interface SettingsDraft {
  tmdbApiKey: string | null;
  tmdbBearerToken: string | null;
  tmdbBaseUrl: string;
  tmdbLanguage: string;
  tmdbFallbackLanguage: string;
  bangumiAccessToken: string | null;
  bangumiUserAgent: string;
  bangumiBaseUrl: string;
  httpProxy: string | null;
  noProxy: string;
}

export function draftFromSettings(settings: Settings): SettingsDraft {
  return {
    tmdbApiKey: null,
    tmdbBearerToken: null,
    tmdbBaseUrl: settings.tmdb.base_url,
    tmdbLanguage: settings.tmdb.language,
    tmdbFallbackLanguage: settings.tmdb.fallback_language,
    bangumiAccessToken: null,
    bangumiUserAgent: settings.bangumi.user_agent,
    bangumiBaseUrl: settings.bangumi.base_url,
    httpProxy: null,
    noProxy: settings.proxy.no_proxy,
  };
}

export function diffSettings(original: Settings, draft: SettingsDraft): SettingsUpdate {
  const update: SettingsUpdate = {};

  if (draft.tmdbApiKey !== null) update.tmdb_api_key = draft.tmdbApiKey;
  if (draft.tmdbBearerToken !== null) update.tmdb_bearer_token = draft.tmdbBearerToken;
  if (draft.tmdbBaseUrl !== original.tmdb.base_url) update.tmdb_base_url = draft.tmdbBaseUrl;
  if (draft.tmdbLanguage !== original.tmdb.language) update.tmdb_language = draft.tmdbLanguage;
  if (draft.tmdbFallbackLanguage !== original.tmdb.fallback_language) {
    update.tmdb_fallback_language = draft.tmdbFallbackLanguage;
  }
  if (draft.bangumiAccessToken !== null) {
    update.bangumi_access_token = draft.bangumiAccessToken;
  }
  if (draft.bangumiUserAgent !== original.bangumi.user_agent) {
    update.bangumi_user_agent = draft.bangumiUserAgent;
  }
  if (draft.bangumiBaseUrl !== original.bangumi.base_url) {
    update.bangumi_base_url = draft.bangumiBaseUrl;
  }
  if (draft.httpProxy !== null) update.http_proxy = draft.httpProxy;
  if (draft.noProxy !== original.proxy.no_proxy) update.no_proxy = draft.noProxy;

  return update;
}
