import { afterEach, describe, expect, it, vi } from "vitest";
import { setCsrfToken } from "@/api/client";
import { cancelTask, getTask, listTaskLogs, listTasks, retryTask, scanLibrary } from "@/api/tasks";

const task = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.5,
  created_at_ms: 1,
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => setCsrfToken(""));

describe("task api", () => {
  it("sends every list filter and parses the page", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        code: 0,
        data: { items: [task], total: 1, page: 2, page_size: 50 },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const page = await listTasks({
      status: "failed",
      type: "scan",
      library_id: 3,
      page: 2,
      page_size: 50,
    });

    expect(page.items[0]).toMatchObject({ id: 7, counts: {} });
    const url = new URL((fetchMock.mock.calls[0]![0] as Request).url);
    expect(url.pathname).toBe("/api/v1/tasks");
    expect(url.searchParams.get("status")).toBe("failed");
    expect(url.searchParams.get("type")).toBe("scan");
    expect(url.searchParams.get("library_id")).toBe("3");
    expect(url.searchParams.get("page")).toBe("2");
    expect(url.searchParams.get("page_size")).toBe("50");
  });

  it("creates a scan task with the request body", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: task }));
    vi.stubGlobal("fetch", fetchMock);

    await scanLibrary(5, { full: true });

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/libraries/5/scan");
    expect(request.method).toBe("POST");
    await expect(request.clone().json()).resolves.toEqual({ full: true });
  });

  it("gets, cancels and retries tasks", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementation(() => Promise.resolve(jsonResponse({ code: 0, data: task })));
    vi.stubGlobal("fetch", fetchMock);

    await getTask(7);
    await cancelTask(7);
    await retryTask(7);

    const calls = fetchMock.mock.calls.map((call) => call[0] as Request);
    expect(calls.map((call) => new URL(call.url).pathname)).toEqual([
      "/api/v1/tasks/7",
      "/api/v1/tasks/7/cancel",
      "/api/v1/tasks/7/retry",
    ]);
    expect(calls.map((call) => call.method)).toEqual(["GET", "POST", "POST"]);
  });

  it("pages task logs with after_id and limit", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: [] }));
    vi.stubGlobal("fetch", fetchMock);

    await listTaskLogs(7, { after_id: 10, limit: 500 });

    const url = new URL((fetchMock.mock.calls[0]![0] as Request).url);
    expect(url.pathname).toBe("/api/v1/tasks/7/logs");
    expect(url.searchParams.get("after_id")).toBe("10");
    expect(url.searchParams.get("limit")).toBe("500");
  });

  it("turns an unparseable task into a 50001 AppError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { id: 7 } })));
    await expect(getTask(7)).rejects.toMatchObject({ code: 50001 });
  });
});
