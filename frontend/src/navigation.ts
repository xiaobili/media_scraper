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

const dashboard: NavItem = {
  name: "dashboard",
  labelKey: "nav.dashboard",
  icon: LayoutDashboard,
  path: "/",
};

const review: NavItem = {
  name: "review",
  labelKey: "nav.review",
  icon: ClipboardCheck,
  path: "/review",
  matchNames: ["review", "reviewEntry"],
  badge: "review",
};

const plans: NavItem = {
  name: "plans",
  labelKey: "nav.plans",
  icon: ClipboardList,
  path: "/plans",
  matchNames: ["plans", "planDetail"],
  badge: "plans",
};

const tasks: NavItem = {
  name: "tasks",
  labelKey: "nav.tasks",
  icon: ListTodo,
  path: "/tasks",
  badge: "tasks",
};

const libraries: NavItem = {
  name: "libraries",
  labelKey: "nav.libraries",
  icon: LibraryBig,
  path: "/libraries",
  matchPrefix: "/libraries",
  excludeNames: ["review"],
};

const sources: NavItem = {
  name: "sources",
  labelKey: "nav.sources",
  icon: Server,
  path: "/sources",
};

const settings: NavItem = {
  name: "settings",
  labelKey: "nav.settings",
  icon: Settings,
  path: "/settings",
  matchPrefix: "/settings",
};

export const workNav: NavItem[] = [dashboard, review, plans, tasks];
export const primaryNav: NavItem[] = [...workNav, libraries];
export const sourcesNav: NavItem = sources;
export const assetNav: NavItem[] = [libraries, sources];
export const systemNav: NavItem[] = [settings];

export const navSections: NavSection[] = [
  { key: "nav.work", items: workNav },
  { key: "nav.assets", items: assetNav },
  { key: "nav.system", items: systemNav },
];

export function isNavItemActive(item: NavItem, routeName: string, path: string): boolean {
  if (item.excludeNames?.includes(routeName)) return false;
  if (item.matchNames?.includes(routeName)) return true;
  if (item.matchPrefix) {
    return path === item.matchPrefix || path.startsWith(`${item.matchPrefix}/`);
  }
  return path === item.path;
}
