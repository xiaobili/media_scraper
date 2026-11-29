import { defineStore } from "pinia";
import { computed, ref } from "vue";

export type ThemePreference = "system" | "dark" | "light";
export type ResolvedTheme = "dark" | "light";
export type Density = "compact" | "comfortable";

const THEME_KEY = "ms.theme";
const DENSITY_KEY = "ms.density";
const SIDEBAR_KEY = "ms.sidebarCollapsed";

const THEME_VALUES: readonly ThemePreference[] = ["system", "dark", "light"];
const DENSITY_VALUES: readonly Density[] = ["compact", "comfortable"];

export function resolveTheme(
  preference: ThemePreference,
  systemPrefersDark: boolean,
): ResolvedTheme {
  if (preference === "system") return systemPrefersDark ? "dark" : "light";
  return preference;
}

function readStorage(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Storage can be unavailable in private windows; the in-memory state still works.
  }
}

function isThemePreference(value: string | null): value is ThemePreference {
  return value !== null && THEME_VALUES.includes(value as ThemePreference);
}

function isDensity(value: string | null): value is Density {
  return value !== null && DENSITY_VALUES.includes(value as Density);
}

export const useUiStore = defineStore("ui", () => {
  const themePreference = ref<ThemePreference>("system");
  const density = ref<Density>("compact");
  const sidebarCollapsed = ref(false);
  const systemPrefersDark = ref(true);

  let started = false;
  let mediaQuery: MediaQueryList | null = null;

  const resolvedTheme = computed<ResolvedTheme>(() =>
    resolveTheme(themePreference.value, systemPrefersDark.value),
  );

  function applyTheme(): void {
    const root = document.documentElement;
    root.dataset.theme = resolvedTheme.value === "dark" ? "ms-dark" : "ms-light";
    root.dataset.colorScheme = resolvedTheme.value;
  }

  function applyDensity(): void {
    document.documentElement.dataset.density = density.value;
  }

  function handleSystemThemeChange(event: MediaQueryListEvent): void {
    systemPrefersDark.value = event.matches;
    applyTheme();
  }

  function init(): void {
    const storedTheme = readStorage(THEME_KEY);
    if (isThemePreference(storedTheme)) themePreference.value = storedTheme;

    const storedDensity = readStorage(DENSITY_KEY);
    if (isDensity(storedDensity)) density.value = storedDensity;

    sidebarCollapsed.value = readStorage(SIDEBAR_KEY) === "1";

    if (typeof window !== "undefined" && typeof window.matchMedia === "function") {
      mediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
      systemPrefersDark.value = mediaQuery.matches;
      if (!started) {
        mediaQuery.addEventListener("change", handleSystemThemeChange);
        started = true;
      }
    }

    applyTheme();
    applyDensity();
  }

  function setTheme(preference: ThemePreference): void {
    themePreference.value = preference;
    writeStorage(THEME_KEY, preference);
    applyTheme();
  }

  function setDensity(next: Density): void {
    density.value = next;
    writeStorage(DENSITY_KEY, next);
    applyDensity();
  }

  function toggleSidebar(): void {
    sidebarCollapsed.value = !sidebarCollapsed.value;
    writeStorage(SIDEBAR_KEY, sidebarCollapsed.value ? "1" : "0");
  }

  return {
    themePreference,
    density,
    sidebarCollapsed,
    resolvedTheme,
    init,
    setTheme,
    setDensity,
    toggleSidebar,
  };
});
