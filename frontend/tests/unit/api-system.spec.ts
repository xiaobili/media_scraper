import { afterEach, describe, expect, it, vi } from "vitest";
import { NETWORK_ERROR_CODE } from "@/api/normalize";
import { getHealth } from "@/api/system";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => vi.unstubAllGlobals());

describe("health api", () => {
  it("returns ok", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ status: "ok", database: "ok" })),
    );
    await expect(getHealth()).resolves.toEqual({ status: "ok", database: "ok" });
  });

  it("returns degraded on 503", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({ status: "degraded", database: "unavailable" }, 503),
      ),
    );
    await expect(getHealth()).resolves.toEqual({
      status: "degraded",
      database: "unavailable",
    });
  });

  it("wraps network failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    await expect(getHealth()).rejects.toMatchObject({ code: NETWORK_ERROR_CODE });
  });
});
