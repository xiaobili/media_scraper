import { createMemoryHistory, createRouter } from "vue-router";
import { describe, expect, it, vi } from "vitest";
import { createUnauthorizedRedirect, installGuards, type SessionBoot } from "@/router/guards";
import { createAppRouter, routes } from "@/router";
import type { SessionMode } from "@/stores/session";

function fakeSession(mode: SessionMode, authenticated = mode === "authenticated"): SessionBoot {
  return {
    mode,
    isAuthenticated: authenticated,
    load: vi.fn<() => Promise<void>>(async () => {}),
    clear: vi.fn<() => void>(),
  };
}

function makeRouter() {
  return createRouter({ history: createMemoryHistory(), routes });
}

describe("router guards", () => {
  it.each(["/sources", "/libraries", "/libraries/new", "/libraries/1", "/tasks"])(
    "sends unauthenticated %s to login with returnTo",
    async (path) => {
      const router = makeRouter();
      installGuards(router, fakeSession("login"));
      await router.push(path);

      expect(router.currentRoute.value.name).toBe("login");
      expect(router.currentRoute.value.query.returnTo).toBe(path);
    },
  );

  it("allows authenticated users into the asset and task pages", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("authenticated"));

    await router.push("/libraries");
    expect(router.currentRoute.value.name).toBe("libraries");

    await router.push("/sources");
    expect(router.currentRoute.value.name).toBe("sources");

    await router.push("/tasks");
    expect(router.currentRoute.value.name).toBe("tasks");
  });

  it("matches asset routes before the numeric detail route and sets titles", async () => {
    const router = makeRouter();

    expect(router.resolve("/libraries/new").name).toBe("libraryNew");
    expect(router.resolve("/libraries/12").name).toBe("libraryDetail");
    expect(router.resolve("/sources").meta.titleKey).toBe("nav.sources");
    expect(router.resolve("/libraries").meta.titleKey).toBe("nav.libraries");
    expect(router.resolve("/libraries/new").meta.titleKey).toBe("library.createTitle");
    expect(router.resolve("/libraries/12").meta.titleKey).toBe("library.detailTitle");
    expect(router.resolve("/tasks").name).toBe("tasks");
    expect(router.resolve("/tasks").meta.titleKey).toBe("nav.tasks");

    await router.push("/libraries/abc");
    expect(router.currentRoute.value.name).toBe("dashboard");
  });

  it("registers the review routes", async () => {
    const router = makeRouter();
    expect(router.resolve("/review").name).toBe("reviewEntry");
    expect(router.resolve("/libraries/3/review").name).toBe("review");
    expect(router.resolve("/libraries/3/review").meta.titleKey).toBe("review.title");

    installGuards(router, fakeSession("login"));
    await router.push("/libraries/3/review");
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.returnTo).toBe("/libraries/3/review");
  });

  it("registers the plan routes", async () => {
    const router = makeRouter();
    expect(router.resolve("/plans").name).toBe("plans");
    expect(router.resolve("/plans").meta.titleKey).toBe("nav.plans");
    expect(router.resolve("/plans/42").name).toBe("planDetail");
    expect(router.resolve("/plans/42").meta.titleKey).toBe("plan.detailTitle");
    await router.push("/plans/abc");
    expect(router.currentRoute.value.name).toBe("dashboard");
  });

  it("sends unauthenticated users to login with returnTo", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("login"));
    await router.push("/");
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.returnTo).toBe("/");
  });

  it("sends setup-required users to setup", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("setup"));
    await router.push("/");
    expect(router.currentRoute.value.name).toBe("setup");
  });

  it("sends boot errors to the unavailable page", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("error"));
    await router.push("/");
    expect(router.currentRoute.value.name).toBe("unavailable");
  });

  it("allows authenticated users into the dashboard", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("authenticated"));
    await router.push("/");
    expect(router.currentRoute.value.name).toBe("dashboard");
  });

  it("redirects authenticated users away from login and setup", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("authenticated"));
    await router.push("/login");
    expect(router.currentRoute.value.name).toBe("dashboard");

    await router.push("/setup");
    expect(router.currentRoute.value.name).toBe("dashboard");
  });

  it("keeps an authenticated returnTo and rejects an external one", async () => {
    const router = makeRouter();
    installGuards(router, fakeSession("authenticated"));
    await router.push({ name: "login", query: { returnTo: "/?tab=x" } });
    expect(router.currentRoute.value.fullPath).toBe("/?tab=x");

    await router.push({ name: "login", query: { returnTo: "https://evil.example" } });
    expect(router.currentRoute.value.fullPath).toBe("/");
  });

  it("creates an app router with the public and private routes", () => {
    const router = createAppRouter();
    expect(router.getRoutes().some((route) => route.name === "login")).toBe(true);
    expect(router.getRoutes().some((route) => route.name === "dashboard")).toBe(true);
  });

  it("sends login to setup when setup is required and setup to login when initialized", async () => {
    const setupRouter = makeRouter();
    installGuards(setupRouter, fakeSession("setup"));
    await setupRouter.push("/login");
    expect(setupRouter.currentRoute.value.name).toBe("setup");

    const loginRouter = makeRouter();
    installGuards(loginRouter, fakeSession("login"));
    await loginRouter.push("/setup");
    expect(loginRouter.currentRoute.value.name).toBe("login");
    expect(loginRouter.currentRoute.value.query.initialized).toBe("1");
  });
});

describe("unauthorized redirect", () => {
  it("clears the session and redirects once for concurrent 401s", async () => {
    const router = makeRouter();
    await router.push("/");
    const session = fakeSession("authenticated");
    const redirect = createUnauthorizedRedirect(router, session);
    const push = vi.spyOn(router, "push");

    redirect();
    redirect();
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(session.clear).toHaveBeenCalledTimes(1);
    expect(push).toHaveBeenCalledTimes(1);
    expect(router.currentRoute.value.name).toBe("login");
  });

  it("does nothing when the user is not authenticated", async () => {
    const router = makeRouter();
    await router.push("/");
    const session = fakeSession("login");
    const redirect = createUnauthorizedRedirect(router, session);
    const push = vi.spyOn(router, "push");

    redirect();
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(session.clear).not.toHaveBeenCalled();
    expect(push).not.toHaveBeenCalled();
    expect(router.currentRoute.value.name).toBe("dashboard");
  });
});
