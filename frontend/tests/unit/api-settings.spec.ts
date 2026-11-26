import { afterEach, describe, expect, it, vi } from "vitest";
import { setCsrfToken } from "@/api/client";
import { getSettings, updateSettings } from "@/api/settings";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const settings = {
  tmdb: {
    api_key_configured: true,
    bearer_token_configured: false,
    base_url: "https://api.themoviedb.org/3",
    language: "zh-CN",
    fallback_language: "en-US",
  },
  bangumi: {
    access_token_configured: false,
    user_agent: "media-scraper/0.1",
    base_url: "https://api.bgm.tv/v0",
  },
  proxy: { http_proxy_configured: false, no_proxy: "localhost" },
};

afterEach(() => setCsrfToken(""));

describe("settings api", () => {
  it("unwraps the settings envelope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: settings })),
    );

    await expect(getSettings()).resolves.toEqual(settings);
  });

  it("patches only the provided fields with CSRF", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ code: 0, data: settings }));
    vi.stubGlobal("fetch", fetchMock);
    setCsrfToken("csrf");

    await expect(updateSettings({ tmdb_api_key: "new-key" })).resolves.toEqual(settings);

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(request.method).toBe("PATCH");
    expect(await request.json()).toEqual({ tmdb_api_key: "new-key" });
    expect(request.headers.get("X-CSRF-Token")).toBe("csrf");
  });

  it("turns a business error into an AppError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse(
          { code: 42201, message: "TMDB Base URL 必须是 http(s) 地址", detail: null },
          400,
        ),
      ),
    );

    await expect(updateSettings({ tmdb_base_url: "ftp://bad" })).rejects.toMatchObject({
      code: 42201,
      httpStatus: 400,
      message: "TMDB Base URL 必须是 http(s) 地址",
    });
  });
});
