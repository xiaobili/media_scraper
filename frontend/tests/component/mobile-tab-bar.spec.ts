import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, describe, expect, it } from "vitest";
import MobileTabBar from "@/components/shell/MobileTabBar.vue";
import { i18n } from "@/i18n";
import { useSessionStore } from "@/stores/session";

async function mountBar(path = "/plans") {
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
      { path: "/login", name: "login", component: { template: "<div />" } },
    ],
  });
  await router.push(path);
  await router.isReady();
  const wrapper = mount(MobileTabBar, {
    global: { plugins: [pinia, i18n, router] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, router, pinia };
}

function moreSettings(): HTMLElement {
  const link = document.querySelector<HTMLElement>("[data-testid='mobile-more-settings']");
  if (!link) throw new Error("settings link missing");
  return link;
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("MobileTabBar", () => {
  it("renders the four main entries", async () => {
    const { wrapper } = await mountBar();
    expect(wrapper.text()).toContain("审核");
    expect(wrapper.text()).toContain("计划");
    expect(wrapper.text()).toContain("任务");
    expect(wrapper.text()).toContain("更多");
  });

  it("marks the current section", async () => {
    const { wrapper } = await mountBar("/plans");
    expect(wrapper.get("[data-testid='mobile-tab-plans']").attributes("aria-current")).toBe(
      "page",
    );
    expect(
      wrapper.get("[data-testid='mobile-tab-tasks']").attributes("aria-current"),
    ).toBeUndefined();
  });

  it("opens the more drawer and navigates to settings", async () => {
    const { wrapper, router, pinia } = await mountBar();
    const session = useSessionStore(pinia);
    session.applyAuth({
      user: { id: 1, username: "admin", created_at_ms: 1 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
    await wrapper.get("[data-testid='mobile-tab-more']").trigger("click");
    await flushPromises();
    expect(wrapper.get("[data-testid='mobile-tab-more']").attributes("aria-expanded")).toBe(
      "true",
    );

    moreSettings().click();
    await flushPromises();
    expect(router.currentRoute.value.path).toBe("/settings");
  });

  it("hides logout when authentication is disabled", async () => {
    const { wrapper, pinia } = await mountBar();
    const session = useSessionStore(pinia);
    session.applyAuth({
      user: { id: 0, username: "admin", created_at_ms: 1 },
      csrf_token: "",
      auth_disabled: true,
    });
    await wrapper.get("[data-testid='mobile-tab-more']").trigger("click");
    await flushPromises();
    expect(document.querySelector("[data-testid='mobile-more-logout']")).toBeNull();
  });
});
