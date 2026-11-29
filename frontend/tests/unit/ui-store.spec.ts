import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { resolveTheme, useUiStore } from "@/stores/ui";
import { installMatchMedia } from "../setup";

describe("resolveTheme", () => {
  it.each([
    ["system", true, "dark"],
    ["system", false, "light"],
    ["dark", false, "dark"],
    ["light", true, "light"],
  ] as const)("%s + systemDark=%s -> %s", (preference, systemPrefersDark, expected) => {
    expect(resolveTheme(preference, systemPrefersDark)).toBe(expected);
  });
});

describe("ui store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("defaults to dark when the system prefers dark", () => {
    const ui = useUiStore();
    ui.init();
    expect(ui.themePreference).toBe("system");
    expect(ui.resolvedTheme).toBe("dark");
    expect(document.documentElement.dataset.theme).toBe("ms-dark");
  });

  it("resolves system light to ms-light", () => {
    installMatchMedia(false);
    const ui = useUiStore();
    ui.init();
    expect(ui.resolvedTheme).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("ms-light");
  });

  it("restores a stored preference and ignores invalid values", () => {
    localStorage.setItem("ms.theme", "light");
    const ui = useUiStore();
    ui.init();
    expect(ui.resolvedTheme).toBe("light");

    localStorage.setItem("ms.theme", "neon");
    setActivePinia(createPinia());
    const other = useUiStore();
    other.init();
    expect(other.themePreference).toBe("system");
  });

  it("persists theme and density", () => {
    const ui = useUiStore();
    ui.init();
    ui.setTheme("light");
    ui.setDensity("compact");

    expect(localStorage.getItem("ms.theme")).toBe("light");
    expect(localStorage.getItem("ms.density")).toBe("compact");
    expect(document.documentElement.dataset.theme).toBe("ms-light");
    expect(document.documentElement.dataset.density).toBe("compact");
  });

  it("does not throw when localStorage is unavailable", () => {
    const getItem = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const setItem = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const ui = useUiStore();
    expect(() => ui.init()).not.toThrow();
    expect(() => ui.setTheme("dark")).not.toThrow();
    getItem.mockRestore();
    setItem.mockRestore();
  });

  it("follows system changes while the preference is system", () => {
    let listener: ((event: MediaQueryListEvent) => void) | undefined;
    installMatchMedia(true);
    vi.stubGlobal("matchMedia", (query: string) => ({
      matches: true,
      media: query,
      onchange: null,
      addEventListener: (_type: string, callback: (event: MediaQueryListEvent) => void) => {
        listener = callback;
      },
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    const ui = useUiStore();
    ui.init();
    expect(ui.resolvedTheme).toBe("dark");

    listener?.({ matches: false } as MediaQueryListEvent);
    expect(ui.resolvedTheme).toBe("light");
  });
});
