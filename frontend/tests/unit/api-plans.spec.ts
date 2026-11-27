import { afterEach, describe, expect, it, vi } from "vitest";
import { setCsrfToken } from "@/api/client";
import {
  confirmPlan,
  createPlan,
  executePlan,
  getPlan,
  retryFailedPlanItems,
  undoPlan,
} from "@/api/plans";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const plan = {
  id: 42,
  library_id: 3,
  kind: "apply",
  mode: "archive",
  status: "draft",
  undo_of_plan_id: null,
  summary: { items: 2, archive: 2 },
  created_at_ms: 1,
  confirmed_at_ms: null,
  executed_at_ms: null,
  undone_at_ms: null,
  items: [],
};

const task = { id: 9, type: "execute", status: "pending", progress: 0, created_at_ms: 1 };

afterEach(() => setCsrfToken(""));

describe("plan api", () => {
  it("gets a plan detail with defaults", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: plan }));
    vi.stubGlobal("fetch", fetchMock);
    const result = await getPlan(42);
    expect(result).toMatchObject({ id: 42, kind: "apply", items: [] });
    const url = new URL((fetchMock.mock.calls[0]![0] as Request).url);
    expect(url.pathname).toBe("/api/v1/plans/42");
  });

  it("creates a plan with the selected mode", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: task }));
    vi.stubGlobal("fetch", fetchMock);
    const created = await createPlan(3, "archive");
    expect(created.id).toBe(9);
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/libraries/3/plans");
    expect(request.method).toBe("POST");
    expect(await request.json()).toEqual({ mode: "archive" });
  });

  it("creates a scoped plan with the requested series IDs", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: task }));
    vi.stubGlobal("fetch", fetchMock);
    await createPlan(3, "rename_in_place", [10, 11]);

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(await request.json()).toEqual({
      mode: "rename_in_place",
      series_ids: [10, 11],
    });
  });

  it("confirms and returns the updated plan", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ code: 0, data: { ...plan, status: "confirmed" } }));
    vi.stubGlobal("fetch", fetchMock);
    const result = await confirmPlan(42);
    expect(result.status).toBe("confirmed");
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe("/api/v1/plans/42/confirm");
    expect(request.method).toBe("POST");
  });

  it.each([
    ["execute", executePlan, "/api/v1/plans/42/execute"],
    ["undo", undoPlan, "/api/v1/plans/42/undo"],
    ["retry-failed", retryFailedPlanItems, "/api/v1/plans/42/retry-failed"],
  ] as const)("posts %s and parses the task", async (_name, call, path) => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: task }));
    vi.stubGlobal("fetch", fetchMock);
    const result = await call(42);
    expect(result).toMatchObject({ id: 9, type: "execute", status: "pending" });
    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(new URL(request.url).pathname).toBe(path);
    expect(request.method).toBe("POST");
  });
});
