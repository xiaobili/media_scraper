import { createPinia, setActivePinia } from "pinia";
import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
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
    attachTo: document.body,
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
    wrapper.unmount();
  });

  it("closes when clicking outside", async () => {
    const { wrapper } = mountMenu();
    const details = wrapper.get("details").element as HTMLDetailsElement;
    details.open = true;
    await nextTick();

    document.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true }));
    await nextTick();

    expect(details.open).toBe(false);
    wrapper.unmount();
  });

  it("stays open when clicking inside", async () => {
    const { wrapper } = mountMenu();
    const details = wrapper.get("details").element as HTMLDetailsElement;
    details.open = true;
    await nextTick();

    wrapper
      .get("[data-testid='user-settings']")
      .element.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true }));
    await nextTick();

    expect(details.open).toBe(true);
    wrapper.unmount();
  });

  it("closes on Escape and returns focus to the trigger", async () => {
    const { wrapper } = mountMenu();
    const details = wrapper.get("details").element as HTMLDetailsElement;
    const summary = wrapper.get("summary").element as HTMLElement;
    details.open = true;
    await nextTick();

    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await nextTick();

    expect(details.open).toBe(false);
    expect(document.activeElement).toBe(summary);
    wrapper.unmount();
  });
});
