import { afterEach, describe, expect, it, vi } from "vitest";
import { setCsrfToken } from "@/api/client";
import {
  clearSeriesMatch,
  getSeries,
  listCandidates,
  listSeries,
  listSeriesFiles,
  matchLibrary,
  matchSeries,
  scrapeSeries,
} from "@/api/series";

const series = {
  id: 7,
  library_id: 3,
  folder_path: "/tv/Show",
  parsed_title: "Show",
  media_type: "tv",
  match_state: "unmatched",
};

const task = { id: 9, type: "scrape", status: "pending", progress: 0, created_at_ms: 1 };

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => setCsrfToken(""));

describe("series api", () => {
  it("sends list filters and aborts with the caller signal", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        jsonResponse({ code: 0, data: { items: [series], total: 1, page: 2, page_size: 50 } }),
      );
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();

    const page = await listSeries(
      3,
      { state: "low_confidence", q: "show", page: 2, page_size: 50 },
      { signal: controller.signal },
    );

    expect(page.total).toBe(1);
    const request = fetchMock.mock.calls[0]![0] as Request;
    const url = new URL(request.url);
    expect(url.pathname).toBe("/api/v1/libraries/3/series");
    expect(url.searchParams.get("state")).toBe("low_confidence");
    expect(url.searchParams.get("q")).toBe("show");
    expect(url.searchParams.get("page")).toBe("2");
    expect(request.signal.aborted).toBe(false);
    controller.abort();
    expect(request.signal.aborted).toBe(true);
  });

  it("gets a detail, its files and its candidates", async () => {
    const fetchMock = vi.fn().mockImplementation((request: Request) => {
      const path = new URL(request.url).pathname;
      if (path.endsWith("/files")) return Promise.resolve(jsonResponse({ code: 0, data: [] }));
      if (path.endsWith("/candidates")) return Promise.resolve(jsonResponse({ code: 0, data: [] }));
      return Promise.resolve(jsonResponse({ code: 0, data: series }));
    });
    vi.stubGlobal("fetch", fetchMock);

    await getSeries(7);
    await listSeriesFiles(7);
    await listCandidates(7, { query: "show", provider: "tmdb" });

    const calls = fetchMock.mock.calls.map((call) => call[0] as Request);
    expect(calls.map((call) => new URL(call.url).pathname)).toEqual([
      "/api/v1/series/7",
      "/api/v1/series/7/files",
      "/api/v1/series/7/candidates",
    ]);
    expect(new URL(calls[2]!.url).searchParams.get("provider")).toBe("tmdb");
  });

  it("locks, clears, scrapes and auto-matches", async () => {
    const fetchMock = vi.fn().mockImplementation((request: Request) => {
      const path = new URL(request.url).pathname;
      if (
        path.endsWith("/scrape") ||
        (path.endsWith("/match") && path.startsWith("/api/v1/libraries"))
      ) {
        return Promise.resolve(jsonResponse({ code: 0, data: task }));
      }
      return Promise.resolve(jsonResponse({ code: 0, data: series }));
    });
    vi.stubGlobal("fetch", fetchMock);

    await matchSeries(7, { provider: "tmdb", subject_id: "100", lock: true });
    await clearSeriesMatch(7);
    await scrapeSeries(7, {});
    await matchLibrary(3);

    const calls = fetchMock.mock.calls.map((call) => call[0] as Request);
    expect(calls.map((call) => new URL(call.url).pathname)).toEqual([
      "/api/v1/series/7/match",
      "/api/v1/series/7/match",
      "/api/v1/series/7/scrape",
      "/api/v1/libraries/3/match",
    ]);
    expect(calls.map((call) => call.method)).toEqual(["PATCH", "DELETE", "POST", "POST"]);
    await expect(calls[0]!.clone().json()).resolves.toEqual({
      provider: "tmdb",
      subject_id: "100",
      lock: true,
    });
    await expect(calls[2]!.clone().json()).resolves.toEqual({});
  });
});
