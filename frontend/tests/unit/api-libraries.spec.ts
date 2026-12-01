import { afterEach, describe, expect, it, vi } from "vitest";
import {
  createLibrary,
  createStrmPlan,
  deleteLibrary,
  deleteStrmConfig,
  getLibrary,
  listLibraries,
  updateLibrary,
  updateStrmConfig,
} from "@/api/libraries";
import { setCsrfToken } from "@/api/client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const validLibrary = {
  id: 1,
  name: "剧集库",
  endpoint_id: 1,
  root_path: "/media/tv",
  media_type: "tv",
  default_provider: "tmdb",
  provider_fallback: [],
  language: "zh-CN",
  exclusions: {},
  templates: {},
  execution_concurrency: 4,
  write_options: {
    nfo: true,
    images: {
      enabled: true,
      poster: true,
      fanart: true,
      season_poster: true,
      thumb: true,
    },
  },
  scan_schedule: null,
  auto_execute: false,
  writable: true,
  effective_writable: true,
  read_only_reason: null,
  stats: { series: 1, episodes: 2, unrecognized: 0, review_pending: 0, missing_files: 0 },
  last_scan_at_ms: null,
  created_at_ms: 1,
  updated_at_ms: 1,
};

afterEach(() => setCsrfToken(""));

describe("libraries api", () => {
  it("lists and parses libraries", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: [validLibrary] })),
    );

    await expect(listLibraries()).resolves.toEqual([validLibrary]);
  });

  it("gets a single library", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: validLibrary }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getLibrary(1)).resolves.toMatchObject({ name: "剧集库" });
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/libraries/1");
  });

  it("posts a library create payload", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: validLibrary }));
    vi.stubGlobal("fetch", fetchMock);

    await createLibrary({
      name: "剧集库",
      endpoint_id: 1,
      root_path: "/media/tv",
      media_type: "tv",
      language: "zh-CN",
      execution_concurrency: 4,
      auto_execute: false,
    });

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/libraries");
    expect(request.method).toBe("POST");
    await expect(request.clone().json()).resolves.toEqual({
      name: "剧集库",
      endpoint_id: 1,
      root_path: "/media/tv",
      media_type: "tv",
      language: "zh-CN",
      execution_concurrency: 4,
      auto_execute: false,
    });
  });

  it("patches a library", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: validLibrary }));
    vi.stubGlobal("fetch", fetchMock);

    await updateLibrary(1, { name: "改名" });

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(request.method).toBe("PATCH");
    expect(new URL(request.url).pathname).toBe("/api/v1/libraries/1");
  });

  it("deletes a library", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { ok: true } }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(deleteLibrary(1)).resolves.toBeUndefined();
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(request.method).toBe("DELETE");
  });

  it("updates strm config with keep_old_artifacts", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: validLibrary }));
    vi.stubGlobal("fetch", fetchMock);

    await updateStrmConfig(
      1,
      {
        mode: "local_mirror",
        endpoint_id: 2,
        root_path: "/mirror/tv",
        write_options: { nfo: true, poster: true },
      },
      true,
    );

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/libraries/1/strm");
    expect(request.method).toBe("PUT");
    await expect(request.clone().json()).resolves.toEqual({
      config: {
        mode: "local_mirror",
        endpoint_id: 2,
        root_path: "/mirror/tv",
        write_options: { nfo: true, poster: true },
      },
      keep_old_artifacts: true,
    });
  });

  it("deletes strm config", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: validLibrary }));
    vi.stubGlobal("fetch", fetchMock);

    await deleteStrmConfig(1, true);

    const request = fetchMock.mock.calls[0]![0] as Request;
    const url = new URL(request.url);
    expect(url.pathname).toBe("/api/v1/libraries/1/strm");
    expect(url.searchParams.get("keep_old_artifacts")).toBe("true");
    expect(request.method).toBe("DELETE");
  });

  it("creates a strm plan", async () => {
    const task = { id: 9, type: "plan", status: "pending", progress: 0, created_at_ms: 1 };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: task }));
    vi.stubGlobal("fetch", fetchMock);

    await createStrmPlan(1, [4, 5]);

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/libraries/1/strm-plans");
    await expect(request.clone().json()).resolves.toEqual({ series_ids: [4, 5] });
  });

  it("passes keep_old_artifacts when deleting a library", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { ok: true } }));
    vi.stubGlobal("fetch", fetchMock);

    await deleteLibrary(1, { keepOldArtifacts: true });

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).searchParams.get("keep_old_artifacts")).toBe("true");
  });

  it("passes through a 40902 root overlap error", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          jsonResponse({ code: 40902, message: "库根路径与已有媒体库重叠", detail: null }, 409),
        ),
    );

    await expect(
      createLibrary({
        name: "剧集库",
        endpoint_id: 1,
        root_path: "/media/tv",
        media_type: "tv",
        language: "zh-CN",
        execution_concurrency: 4,
        auto_execute: false,
      }),
    ).rejects.toMatchObject({ code: 40902, httpStatus: 409 });
  });
});
