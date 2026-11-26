import { afterEach, describe, expect, it, vi } from "vitest";
import { listPlanSummaries } from "@/api/plans";
import { setCsrfToken } from "@/api/client";
import { listTasks } from "@/api/tasks";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => setCsrfToken(""));

describe("recent tasks", () => {
  it("sends library and page size filters and parses counts", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        code: 0,
        data: {
          items: [
            {
              id: 7,
              type: "scan",
              status: "running",
              progress: 0.5,
              counts: { done: 5, total: 10 },
              created_at_ms: 1,
            },
          ],
          total: 1,
          page: 1,
          page_size: 5,
        },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const page = await listTasks({ library_id: 3, page_size: 5 });

    expect(page.items[0]).toMatchObject({ id: 7, type: "scan", counts: { done: 5, total: 10 } });
    const request = fetchMock.mock.calls[0]![0] as Request;
    const url = new URL(request.url);
    expect(url.pathname).toBe("/api/v1/tasks");
    expect(url.searchParams.get("library_id")).toBe("3");
    expect(url.searchParams.get("page_size")).toBe("5");
  });

  it("defaults missing counts to an empty object", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({
          code: 0,
          data: {
            items: [
              {
                id: 8,
                type: "scan",
                status: "succeeded",
                progress: 1,
                created_at_ms: 1,
              },
            ],
            total: 1,
            page: 1,
            page_size: 5,
          },
        }),
      ),
    );

    const page = await listTasks({ library_id: 3, page_size: 5 });
    expect(page.items[0]?.counts).toEqual({});
  });
});

describe("recent plans", () => {
  it("sends library and page size filters and parses summary", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        code: 0,
        data: {
          items: [
            {
              id: 42,
              library_id: 3,
              kind: "apply",
              mode: "archive",
              status: "confirmed",
              summary: { items: 128, archive: 128 },
              created_at_ms: 1,
            },
          ],
          total: 1,
          page: 1,
          page_size: 3,
        },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const page = await listPlanSummaries({ library_id: 3, page_size: 3 });

    expect(page.items[0]).toMatchObject({ id: 42, summary: { items: 128 } });
    const request = fetchMock.mock.calls[0]![0] as Request;
    const url = new URL(request.url);
    expect(url.pathname).toBe("/api/v1/plans");
    expect(url.searchParams.get("library_id")).toBe("3");
    expect(url.searchParams.get("page_size")).toBe("3");
  });

  it("defaults missing summary to an empty object", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({
          code: 0,
          data: {
            items: [
              {
                id: 43,
                library_id: 3,
                kind: "apply",
                mode: "rename_in_place",
                status: "draft",
                created_at_ms: 1,
              },
            ],
            total: 1,
            page: 1,
            page_size: 3,
          },
        }),
      ),
    );

    const page = await listPlanSummaries({ library_id: 3, page_size: 3 });
    expect(page.items[0]?.summary).toEqual({});
  });
});
