import { afterEach, describe, expect, it, vi } from "vitest";
import {
  createSource,
  deleteSource,
  listSources,
  preflightSource,
  testSource,
  testStrmUrl,
  updateSource,
} from "@/api/sources";
import { setCsrfToken } from "@/api/client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const validCapabilities = {
  can_list: true,
  can_write: true,
  can_upload: true,
  driver: "local",
  checked_at_ms: 1,
  reason: null,
};

const validSource = {
  id: 1,
  name: "本地 NAS",
  type: "local",
  base_path: "/srv/media",
  base_url: null,
  auth_mode: null,
  username: null,
  capabilities: validCapabilities,
  writable: true,
  last_checked_at_ms: 1,
  last_error: null,
  created_at_ms: 1,
  updated_at_ms: 1,
};

afterEach(() => setCsrfToken(""));

describe("sources api", () => {
  it("lists and parses sources", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: [validSource] })),
    );

    await expect(listSources()).resolves.toEqual([validSource]);
  });

  it("posts the create payload and parses the source", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: validSource }));
    vi.stubGlobal("fetch", fetchMock);

    await createSource({ name: "本地", type: "local", base_path: "/srv/media" });

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/sources");
    expect(request.method).toBe("POST");
    await expect(request.clone().json()).resolves.toEqual({
      name: "本地",
      type: "local",
      base_path: "/srv/media",
    });
  });

  it("patches an existing source", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: validSource }));
    vi.stubGlobal("fetch", fetchMock);

    await updateSource(1, { name: "改名" });

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/sources/1");
    expect(request.method).toBe("PATCH");
    await expect(request.clone().json()).resolves.toEqual({ name: "改名" });
  });

  it("deletes a source", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { ok: true } }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(deleteSource(1)).resolves.toBeUndefined();
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/sources/1");
    expect(request.method).toBe("DELETE");
  });

  it("tests a source connection", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        code: 0,
        data: { ok: true, message: "本地目录可访问", capabilities: validCapabilities },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(testSource(1)).resolves.toMatchObject({ ok: true });
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/sources/1/test");
  });

  it("sends the preflight path", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        code: 0,
        data: { writable: true, message: "目录可写", capabilities: validCapabilities },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await preflightSource(1, "/media/tv");

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/sources/1/preflight");
    await expect(request.clone().json()).resolves.toEqual({ root_path: "/media/tv" });
  });

  it("tests a strm direct link", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        code: 0,
        data: {
          url: "http://nas:5244/d/a.mkv",
          reachable: true,
          status_code: 200,
          error: null,
        },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(testStrmUrl(1, "/a.mkv")).resolves.toMatchObject({
      reachable: true,
    });
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/sources/1/strm-test");
    expect(request.method).toBe("POST");
    await expect(request.clone().json()).resolves.toEqual({ path: "/a.mkv" });
  });

  it("turns an unparseable source into a 50001 AppError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { id: 1 } })));

    await expect(listSources()).rejects.toMatchObject({ code: 50001 });
  });
});
