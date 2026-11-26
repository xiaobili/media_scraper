import { describe, expect, it } from "vitest";
import { settingsSchema } from "@/domain/settings";

const payload = {
  tmdb: {
    api_key_configured: true,
    bearer_token_configured: false,
    base_url: "https://api.themoviedb.org/3",
    language: "zh-CN",
    fallback_language: "en-US",
  },
  bangumi: {
    access_token_configured: false,
    user_agent: "media-scraper/0.1 (self-hosted)",
    base_url: "https://api.bgm.tv/v0",
  },
  proxy: { http_proxy_configured: false, no_proxy: "localhost,127.0.0.1" },
};

describe("settings schema", () => {
  it("parses the settings contract and keeps unknown fields", () => {
    const parsed = settingsSchema.parse({ ...payload, future: { enabled: true } });
    expect(parsed.tmdb.api_key_configured).toBe(true);
    expect(parsed.bangumi.user_agent).toContain("media-scraper");
    expect((parsed as Record<string, unknown>).future).toEqual({ enabled: true });
  });

  it("rejects a payload missing a required section", () => {
    expect(() => settingsSchema.parse({ tmdb: payload.tmdb })).toThrow();
  });
});
