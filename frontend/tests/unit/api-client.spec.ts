import { afterEach, describe, expect, it, vi } from "vitest";
import { api, setCsrfToken, setUnauthorizedHandler } from "@/api/client";
import { request } from "@/api/normalize";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

// openapi-fetch may call fetch with a Request or with (url, init); normalize both.
function requestOf(call: unknown[]): Request {
  const input = call[0];
  if (input instanceof Request) return input;
  return new Request(input as string | URL, call[1] as RequestInit);
}

afterEach(() => {
  setCsrfToken("");
  setUnauthorizedHandler(null);
});

describe("api client", () => {
  it("sends the CSRF token on unsafe methods only", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        jsonResponse({
          code: 0,
          data: { setup_required: false, auth_disabled: false, version: "0.1.0" },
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
    setCsrfToken("csrf-token");

    await request(api.GET("/api/v1/auth/status"));
    expect(requestOf(fetchMock.mock.calls[0]!).headers.get("X-CSRF-Token")).toBeNull();

    await request(
      api.POST("/api/v1/auth/login", {
        body: { username: "admin", password: "password123" },
      }),
    );
    expect(requestOf(fetchMock.mock.calls[1]!).headers.get("X-CSRF-Token")).toBe("csrf-token");
  });

  it("omits the CSRF header when no token is set", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 0, data: { ok: true } }));
    vi.stubGlobal("fetch", fetchMock);
    setCsrfToken("");

    await request(api.POST("/api/v1/auth/logout"));
    expect(requestOf(fetchMock.mock.calls[0]!).headers.get("X-CSRF-Token")).toBeNull();
  });

  it("invokes the unauthorized handler on 401 responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          jsonResponse({ code: 40101, message: "未登录或会话已失效", detail: null }, 401),
        ),
    );
    const handler = vi.fn();
    setUnauthorizedHandler(handler);

    await expect(request(api.GET("/api/v1/auth/me"))).rejects.toMatchObject({ code: 40101 });
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("does not call the handler after it is cleared", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          jsonResponse({ code: 40101, message: "未登录或会话已失效", detail: null }, 401),
        ),
    );
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    setUnauthorizedHandler(null);

    await expect(request(api.GET("/api/v1/auth/me"))).rejects.toMatchObject({ code: 40101 });
    expect(handler).not.toHaveBeenCalled();
  });
});
