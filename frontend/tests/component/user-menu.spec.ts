import { createPinia, setActivePinia } from "pinia";
import { mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";
import UserMenu from "@/components/shell/UserMenu.vue";
import { useSessionStore } from "@/stores/session";

function mountMenu() {
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "dashboard", component: { template: "<div />" } },
      { path: "/settings", name: "settings", component: { template: "<div />" } },
      { path: "/login", name: "login", component: { template: "<div />" } },
    ],
  });
  const wrapper = mount(UserMenu, {
    global: { plugins: [pinia, i18n, router] },
  });
  const session = useSessionStore();
  session.applyAuth({
    user: { id: 1, username: "admin", created_at_ms: 1 },
    csrf_token: "csrf",
    auth_disabled: false,
  });
  return { wrapper, router };
}

describe("user menu", () => {
  it("links to settings instead of showing a disabled placeholder", () => {
    const { wrapper } = mountMenu();
    const link = wrapper.get("[data-testid='user-settings']");
    expect(link.element.tagName).toBe("A");
    expect(link.attributes("href")).toBe("/settings");
  });
});
