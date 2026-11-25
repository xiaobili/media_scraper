import { LayoutDashboard } from "@lucide/vue";
import type { Component } from "vue";

export interface NavItem {
  name: string;
  labelKey: string;
  icon: Component;
}

export interface NavSection {
  key: string;
  items: NavItem[];
}

// Stage 0 only lists implemented pages; the rest arrive with stages 1–5.
export const navSections: NavSection[] = [
  {
    key: "nav.work",
    items: [{ name: "dashboard", labelKey: "nav.dashboard", icon: LayoutDashboard }],
  },
];
