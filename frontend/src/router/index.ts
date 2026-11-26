import { createRouter, createWebHistory, type RouteRecordRaw } from "vue-router";

declare module "vue-router" {
  interface RouteMeta {
    public?: boolean;
    titleKey?: string;
  }
}

export const routes: RouteRecordRaw[] = [
  {
    path: "/setup",
    name: "setup",
    component: () => import("@/pages/SetupPage.vue"),
    meta: { public: true, titleKey: "auth.setupTitle" },
  },
  {
    path: "/login",
    name: "login",
    component: () => import("@/pages/LoginPage.vue"),
    meta: { public: true, titleKey: "auth.loginTitle" },
  },
  {
    path: "/unavailable",
    name: "unavailable",
    component: () => import("@/pages/UnavailablePage.vue"),
    meta: { public: true, titleKey: "auth.offlineTitle" },
  },
  ...(import.meta.env.DEV
    ? [
        {
          path: "/dev/tokens",
          name: "devTokens",
          component: () => import("@/pages/DevTokensPage.vue"),
          meta: { public: true, titleKey: "nav.devTokens" },
        },
      ]
    : []),
  {
    path: "/",
    component: () => import("@/components/shell/AppShell.vue"),
    children: [
      {
        path: "",
        name: "dashboard",
        component: () => import("@/pages/DashboardPage.vue"),
        meta: { titleKey: "nav.dashboard" },
      },
      {
        path: "tasks",
        name: "tasks",
        component: () => import("@/pages/TasksPage.vue"),
        meta: { titleKey: "nav.tasks" },
      },
      {
        path: "sources",
        name: "sources",
        component: () => import("@/pages/SourcesPage.vue"),
        meta: { titleKey: "nav.sources" },
      },
      {
        path: "libraries",
        name: "libraries",
        component: () => import("@/pages/LibrariesPage.vue"),
        meta: { titleKey: "nav.libraries" },
      },
      {
        path: "libraries/new",
        name: "libraryNew",
        component: () => import("@/pages/LibraryWizardPage.vue"),
        meta: { titleKey: "library.createTitle" },
      },
      {
        path: "libraries/:id(\\d+)",
        name: "libraryDetail",
        component: () => import("@/pages/LibraryDetailPage.vue"),
        meta: { titleKey: "library.detailTitle" },
      },
      {
        path: "libraries/:id(\\d+)/review",
        name: "review",
        component: () => import("@/pages/ReviewPage.vue"),
        meta: { titleKey: "review.title" },
      },
      {
        path: "review",
        name: "reviewEntry",
        component: () => import("@/pages/ReviewEntryPage.vue"),
        meta: { titleKey: "nav.review" },
      },
      {
        path: "plans",
        name: "plans",
        component: () => import("@/pages/PlansPage.vue"),
        meta: { titleKey: "nav.plans" },
      },
      {
        path: "plans/:id(\\d+)",
        name: "planDetail",
        component: () => import("@/pages/PlanDetailPage.vue"),
        meta: { titleKey: "plan.detailTitle" },
      },
      {
        path: "settings",
        name: "settings",
        component: () => import("@/pages/SettingsPage.vue"),
        meta: { titleKey: "nav.settings" },
      },
    ],
  },
  { path: "/:pathMatch(.*)*", redirect: "/" },
];

export function createAppRouter() {
  return createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    routes,
    scrollBehavior: () => ({ top: 0 }),
  });
}
