import { afterEach, describe, expect, it, vi } from "vitest";
import { clearProviderCache } from "@/api/cache";
import { setCsrfToken } from "@/api/client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => setCsrfToken(""));

describe("cache api", () => {
  it("sends an empty body to clear all providers and returns the count", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ code: 0, data: { cleared: 12 } }));
    vi.stubGlobal("fetch", fetchMock);
    setCsrfToken("csrf");

    await expect(clearProviderCache()).resolves.toBe(12);
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(await request.json()).toEqual({});
    expect(request.headers.get("X-CSRF-Token")).toBe("csrf");
  });

  it("sends the chosen provider", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ code: 0, data: { cleared: 3 } }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(clearProviderCache("tmdb")).resolves.toBe(3);
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(await request.json()).toEqual({ provider: "tmdb" });
  });
});
