import { afterEach, describe, expect, it, vi } from "vitest";
import { changePassword, getAuthStatus, getMe, logout, setup } from "@/api/auth";
import { NETWORK_ERROR_CODE } from "@/api/normalize";
import { setCsrfToken } from "@/api/client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => setCsrfToken(""));

describe("auth api", () => {
  it("unwraps status and me responses", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        jsonResponse({
          code: 0,
          data: { setup_required: true, auth_disabled: false, version: "0.1.0" },
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          code: 0,
          data: {
            user: { id: 1, username: "admin", created_at_ms: 0 },
            csrf_token: "csrf",
            auth_disabled: false,
          },
        }),
      );
    vi.stubGlobal("fetch", fetchMock);

    await expect(getAuthStatus()).resolves.toEqual({
      setup_required: true,
      auth_disabled: false,
      version: "0.1.0",
    });
    await expect(getMe()).resolves.toMatchObject({ user: { id: 1, username: "admin" } });
  });

  it("throws AppError for a setup conflict", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          jsonResponse({ code: 40901, message: "系统已初始化", detail: null }, 409),
        ),
    );
    await expect(setup("admin", "password123")).rejects.toMatchObject({
      code: 40901,
      httpStatus: 409,
      message: "系统已初始化",
    });
  });

  it("wraps network failures with NETWORK_ERROR_CODE", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    await expect(getMe()).rejects.toMatchObject({ code: NETWORK_ERROR_CODE, httpStatus: 0 });
  });

  it("returns void for logout", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { ok: true } })),
    );
    await expect(logout()).resolves.toBeUndefined();
  });

  it("changes the password with the expected body and CSRF header", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ code: 0, data: { ok: true } }));
    vi.stubGlobal("fetch", fetchMock);
    setCsrfToken("csrf");

    await expect(changePassword("old-password", "new-password")).resolves.toBeUndefined();

    const request = fetchMock.mock.calls[0]![0] as Request;
    expect(await request.json()).toEqual({
      current_password: "old-password",
      new_password: "new-password",
    });
    expect(request.headers.get("X-CSRF-Token")).toBe("csrf");
  });
});
