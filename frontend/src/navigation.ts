import {
  ClipboardCheck,
  ClipboardList,
  LayoutDashboard,
  LibraryBig,
  ListTodo,
  Server,
  Settings,
} from "@lucide/vue";
import type { Component } from "vue";

export interface NavItem {
  name: string;
  labelKey: string;
  icon: Component;
  path: string;
  matchPrefix?: string;
  matchNames?: string[];
  excludeNames?: string[];
  badge?: "tasks" | "review" | "plans";
}

export interface NavSection {
  key: string;
  items: NavItem[];
}

// Stage 0 listed the dashboard only; Stage 1 adds the asset pages; Stage 2 adds tasks.
// Stage 3 adds the review workbench with its pending count.
export const navSections: NavSection[] = [
  {
    key: "nav.work",
    items: [
      { name: "dashboard", labelKey: "nav.dashboard", icon: LayoutDashboard, path: "/" },
      {
        name: "review",
        labelKey: "nav.review",
        icon: ClipboardCheck,
        path: "/review",
        matchNames: ["review", "reviewEntry"],
        badge: "review",
      },
      {
        name: "plans",
        labelKey: "nav.plans",
        icon: ClipboardList,
        path: "/plans",
        matchNames: ["plans", "planDetail"],
        badge: "plans",
      },
      {
        name: "tasks",
        labelKey: "nav.tasks",
        icon: ListTodo,
        path: "/tasks",
        badge: "tasks",
      },
    ],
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
        excludeNames: ["review"],
      },
      { name: "sources", labelKey: "nav.sources", icon: Server, path: "/sources" },
    ],
  },
  {
    key: "nav.system",
    items: [
      {
        name: "settings",
        labelKey: "nav.settings",
        icon: Settings,
        path: "/settings",
        matchPrefix: "/settings",
      },
    ],
  },
];
