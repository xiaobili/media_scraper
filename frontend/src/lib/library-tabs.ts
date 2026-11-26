import type { LocationQueryRaw } from "vue-router";

export const LIBRARY_TABS = [
  "overview",
  "series",
  "exclusions",
  "templates",
  "plans",
  "danger",
] as const;

export type LibraryTab = (typeof LIBRARY_TABS)[number];

const TAB_SET = new Set<string>(LIBRARY_TABS);

export function parseLibraryTab(value: unknown): LibraryTab {
  return typeof value === "string" && TAB_SET.has(value)
    ? (value as LibraryTab)
    : "overview";
}

export function libraryTabLabelKey(tab: LibraryTab): string {
  return `library.tabs.${tab}`;
}

export function tabQuery(
  query: LocationQueryRaw,
  tab: LibraryTab,
): LocationQueryRaw {
  const next: LocationQueryRaw = { ...query };
  if (tab === "overview") {
    delete next.tab;
  } else {
    next.tab = tab;
  }
  return next;
}
