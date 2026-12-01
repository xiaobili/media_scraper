import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { describe, expect, it, vi } from "vitest";
import TopNav from "@/components/shell/TopNav.vue";
import { i18n } from "@/i18n";
import { navSections } from "@/navigation";

vi.mock("@/api/libraries", () => ({ listLibraries: vi.fn() }));
vi.mock("@/api/plans", () => ({ listPlanSummaries: vi.fn() }));
vi.mock("@/api/tasks", () => ({ listTasks: vi.fn() }));

const librariesApi = await import("@/api/libraries");
const plansApi = await import("@/api/plans");
const tasksApi = await import("@/api/tasks");

async function mountNav() {
  vi.mocked(librariesApi.listLibraries).mockResolvedValue([]);
  vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
    items: [],
    total: 0,
    page: 1,
    page_size: 1,
  });
  vi.mocked(tasksApi.listTasks).mockResolvedValue({
    items: [],
    total: 0,
    page: 1,
    page_size: 5,
  });

  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "dashboard", component: { template: "<div />" } },
      { path: "/review", name: "reviewEntry", component: { template: "<div />" } },
      { path: "/plans", name: "plans", component: { template: "<div />" } },
      { path: "/tasks", name: "tasks", component: { template: "<div />" } },
      { path: "/libraries", name: "libraries", component: { template: "<div />" } },
      { path: "/sources", name: "sources", component: { template: "<div />" } },
      { path: "/settings", name: "settings", component: { template: "<div />" } },
    ],
  });
  await router.push("/");
  await router.isReady();
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(TopNav, {
    global: { plugins: [pinia, i18n, router, queryPlugin] },
  });
  await flushPromises();
  return { wrapper, router };
}

describe("TopNav", () => {
  it("renders brand, primary links, sources action and command trigger", async () => {
    const { wrapper } = await mountNav();

    expect(wrapper.find('[data-testid="top-nav"]').exists()).toBe(true);
    expect(wrapper.get('[data-testid="brand-icon"]').attributes("src")).toBe("/spider.svg");
    expect(wrapper.get('[data-testid="brand"]').attributes("aria-label")).toBeTruthy();
    expect(wrapper.find("nav[aria-label]").exists()).toBe(true);
    expect(wrapper.find('[data-testid="nav-dashboard"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nav-review"]').exists()).toBe(true);
    expect(
      wrapper.get("nav[aria-label]").find('[data-testid="nav-libraries"]').exists(),
    ).toBe(true);
    expect(
      wrapper.get(".navbar-end").find('[data-testid="nav-sources"]').exists(),
    ).toBe(true);
    expect(wrapper.find('[data-testid="nav-settings"]').exists()).toBe(true);
    expect(wrapper.text()).not.toContain("资产");

    await wrapper.get('[data-testid="command-trigger"]').trigger("click");
    expect(wrapper.emitted("openCommand")).toHaveLength(1);
  });

  it("highlights the libraries nav item on the libraries route", async () => {
    const { wrapper, router } = await mountNav();
    await router.push("/libraries");
    await flushPromises();

    expect(
      wrapper.get('[data-testid="nav-libraries"]').attributes("aria-current"),
    ).toBe("page");
  });

  it("highlights the sources nav item and keeps its accessible label", async () => {
    const { wrapper, router } = await mountNav();
    await router.push("/sources");
    await flushPromises();

    const link = wrapper.get('.navbar-end [data-testid="nav-sources"]');
    expect(link.attributes("aria-current")).toBe("page");
    expect(link.attributes("aria-label")).toBe("媒体源端点");
  });

  it("keeps media items in the assets breadcrumb section", () => {
    const assets = navSections.find((section) => section.key === "nav.assets");
    expect(assets?.items.map((item) => item.name)).toEqual([
      "libraries",
      "sources",
    ]);
  });
});
