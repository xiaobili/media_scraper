import { LayoutDashboard, LibraryBig, Server } from "@lucide/vue";
import type { Component } from "vue";

export interface NavItem {
  name: string;
  labelKey: string;
  icon: Component;
  path: string;
  matchPrefix?: string;
}

export interface NavSection {
  key: string;
  items: NavItem[];
}

// Stage 0 listed the dashboard only; Stage 1 adds the asset pages.
export const navSections: NavSection[] = [
  {
    key: "nav.work",
    items: [{ name: "dashboard", labelKey: "nav.dashboard", icon: LayoutDashboard, path: "/" }],
  },
  {
    key: "nav.assets",
    items: [
      {
        name: "libraries",
        labelKey: "nav.libraries",
        icon: LibraryBig,
        path: "/libraries",
        matchPrefix: "/libraries",
      },
      { name: "sources", labelKey: "nav.sources", icon: Server, path: "/sources" },
    ],
  },
];
