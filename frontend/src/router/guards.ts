import type { Router } from "vue-router";
import { setUnauthorizedHandler } from "@/api/client";
import type { SessionMode } from "@/stores/session";
import { safeReturnTo } from "./return-to";

export interface SessionBoot {
  readonly mode: SessionMode;
  readonly isAuthenticated: boolean;
  load(): Promise<void>;
  clear(): void;
}

export function installGuards(router: Router, session: SessionBoot): void {
  router.beforeEach(async (to) => {
    await session.load();

    if (to.meta.public) {
      if (session.isAuthenticated && (to.name === "login" || to.name === "setup")) {
        return safeReturnTo(to.query.returnTo, "/");
      }
      if (to.name === "login" && session.mode === "setup") {
        return { name: "setup", query: to.query };
      }
      if (to.name === "setup" && session.mode === "login") {
        return { name: "login", query: { ...to.query, initialized: "1" } };
      }
      return true;
    }

    switch (session.mode) {
      case "authenticated":
        return true;
      case "setup":
        return { name: "setup", query: { returnTo: to.fullPath } };
      case "login":
        return { name: "login", query: { returnTo: to.fullPath } };
      default:
        return { name: "unavailable", query: { returnTo: to.fullPath } };
    }
  });
}

export function createUnauthorizedRedirect(router: Router, session: SessionBoot): () => void {
  let redirecting = false;

  return () => {
    if (!session.isAuthenticated || redirecting) return;
    redirecting = true;
    session.clear();
    const returnTo = safeReturnTo(router.currentRoute.value.fullPath);
    void router.push({ name: "login", query: { returnTo } }).finally(() => {
      redirecting = false;
    });
  };
}

export function installUnauthorizedRedirect(router: Router, session: SessionBoot): void {
  setUnauthorizedHandler(createUnauthorizedRedirect(router, session));
}
