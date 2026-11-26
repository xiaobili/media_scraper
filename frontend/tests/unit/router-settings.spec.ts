import { describe, expect, it } from "vitest";
import { navSections } from "@/navigation";
import { routes } from "@/router";

describe("settings route and navigation", () => {
  it("registers /settings under the app shell", () => {
    const shell = routes.find((route) => route.path === "/");
    const settings = shell?.children?.find((route) => route.path === "settings");
    expect(settings?.name).toBe("settings");
    expect(settings?.meta?.titleKey).toBe("nav.settings");
  });

  it("lists settings in the system navigation group", () => {
    const system = navSections.find((section) => section.key === "nav.system");
    expect(system).toBeDefined();
    expect(system?.items).toContainEqual(
      expect.objectContaining({
        name: "settings",
        labelKey: "nav.settings",
        path: "/settings",
      }),
    );
  });
});
