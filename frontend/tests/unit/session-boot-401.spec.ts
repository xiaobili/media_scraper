import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, describe, expect, it, vi } from "vitest";
import { setUnauthorizedHandler } from "@/api/client";
import { installUnauthorizedRedirect } from "@/router/guards";
import { useSessionStore } from "@/stores/session";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

function fetchForBoot(): typeof fetch {
  return vi.fn(async (input: Request | string | URL) => {
    const url =
      typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
    if (url.includes("/api/v1/auth/me")) {
      return jsonResponse({ code: 40101, message: "未登录", detail: null }, 401);
    }
    if (url.includes("/api/v1/auth/status")) {
      return jsonResponse({
        code: 0,
        data: { setup_required: false, auth_disabled: false, version: "0.1.0" },
      });
    }
    throw new Error(`unexpected request: ${url}`);
  }) as unknown as typeof fetch;
}

afterEach(() => {
  setUnauthorizedHandler(null);
});

describe("boot 401 with the real client", () => {
  it("does not redirect when /auth/me fails during boot", async () => {
    vi.stubGlobal("fetch", fetchForBoot());

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: "/", name: "dashboard", component: { template: "<div />" } },
        { path: "/login", name: "login", component: { template: "<div />" } },
      ],
    });
    await router.push("/");
    await router.isReady();

    const pinia = createPinia();
    setActivePinia(pinia);
    const session = useSessionStore(pinia);
    installUnauthorizedRedirect(router, session);

    await session.load();

    expect(session.mode).toBe("login");
    expect(router.currentRoute.value.name).toBe("dashboard");
  });
});
