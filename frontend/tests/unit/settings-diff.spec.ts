import { describe, expect, it } from "vitest";
import type { Settings } from "@/domain/settings";
import { diffSettings } from "@/lib/settings";

const settings: Settings = {
  tmdb: {
    api_key_configured: true,
    bearer_token_configured: true,
    base_url: "https://api.themoviedb.org/3",
    language: "zh-CN",
    fallback_language: "en-US",
  },
  bangumi: {
    access_token_configured: true,
    user_agent: "media-scraper/0.1",
    base_url: "https://api.bgm.tv/v0",
  },
  proxy: { http_proxy_configured: true, no_proxy: "localhost" },
};

describe("diffSettings", () => {
  it("omits untouched secrets and unchanged fields", () => {
    expect(
      diffSettings(settings, {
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
      }),
    ).toEqual({});
  });

  it("sends empty strings for cleared secrets and changed non-secrets", () => {
    expect(
      diffSettings(settings, {
        tmdbApiKey: "",
        tmdbBearerToken: "new-token",
        tmdbBaseUrl: "",
        tmdbLanguage: "ja-JP",
        tmdbFallbackLanguage: settings.tmdb.fallback_language,
        bangumiAccessToken: null,
        bangumiUserAgent: "",
        bangumiBaseUrl: settings.bangumi.base_url,
        httpProxy: "",
        noProxy: "",
      }),
    ).toEqual({
      tmdb_api_key: "",
      tmdb_bearer_token: "new-token",
      tmdb_base_url: "",
      tmdb_language: "ja-JP",
      bangumi_user_agent: "",
      http_proxy: "",
      no_proxy: "",
    });
  });
});
