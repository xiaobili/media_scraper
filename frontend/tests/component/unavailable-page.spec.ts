import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { describe, expect, it, vi } from "vitest";
import { i18n } from "@/i18n";
import UnavailablePage from "@/pages/UnavailablePage.vue";
import { useSessionStore } from "@/stores/session";

describe("UnavailablePage", () => {
  it("retries and returns to the requested path", async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: "/unavailable", name: "unavailable", component: UnavailablePage },
        { path: "/", name: "dashboard", component: { template: "<div />" } },
      ],
    });
    await router.push({ name: "unavailable", query: { returnTo: "/" } });
    await router.isReady();
    const pinia = createPinia();
    setActivePinia(pinia);
    const session = useSessionStore(pinia);
    vi.spyOn(session, "retry").mockImplementation(async () => {
      session.applyAuth({
        user: { id: 1, username: "admin", created_at_ms: 0 },
        csrf_token: "csrf",
        auth_disabled: false,
      });
    });

    const wrapper = mount(UnavailablePage, { global: { plugins: [i18n, router, pinia] } });
    await wrapper.get('[data-testid="retry"]').trigger("click");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("dashboard");
  });
});
