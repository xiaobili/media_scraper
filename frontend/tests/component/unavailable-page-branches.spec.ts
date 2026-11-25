import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError, NETWORK_ERROR_CODE } from "@/api/normalize";
import { i18n } from "@/i18n";
import UnavailablePage from "@/pages/UnavailablePage.vue";
import { useSessionStore } from "@/stores/session";

vi.mock("@/api/auth", () => ({
  getMe: vi.fn(),
  getAuthStatus: vi.fn(),
  login: vi.fn(),
  setup: vi.fn(),
  logout: vi.fn(),
}));

const authApi = await import("@/api/auth");

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/unavailable", name: "unavailable", component: UnavailablePage },
      { path: "/setup", name: "setup", component: { template: "<div />" } },
      { path: "/login", name: "login", component: { template: "<div />" } },
      { path: "/", name: "dashboard", component: { template: "<div />" } },
    ],
  });
}

async function mountPage() {
  const router = makeRouter();
  await router.push({ name: "unavailable", query: { returnTo: "/" } });
  await router.isReady();
  const pinia = createPinia();
  setActivePinia(pinia);
  useSessionStore(pinia);
  const wrapper = mount(UnavailablePage, { global: { plugins: [i18n, router, pinia] } });
  return { wrapper, router };
}

describe("UnavailablePage retry branches", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("navigates to setup when retry resolves to setup mode", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(new AppError(40101, "未登录", 401));
    vi.mocked(authApi.getAuthStatus).mockResolvedValue({
      setup_required: true,
      auth_disabled: false,
      version: "0.1.0",
    });

    const { wrapper, router } = await mountPage();
    await wrapper.get('[data-testid="retry"]').trigger("click");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("setup");
  });

  it("navigates to login when retry resolves to login mode", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(new AppError(40101, "未登录", 401));
    vi.mocked(authApi.getAuthStatus).mockResolvedValue({
      setup_required: false,
      auth_disabled: false,
      version: "0.1.0",
    });

    const { wrapper, router } = await mountPage();
    await wrapper.get('[data-testid="retry"]').trigger("click");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("login");
  });

  it("stays on the page and shows the network message when retry still fails", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(new AppError(NETWORK_ERROR_CODE, "无法连接", 0));

    const { wrapper, router } = await mountPage();
    await wrapper.get('[data-testid="retry"]').trigger("click");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("unavailable");
    expect(wrapper.get('[role="alert"]').text()).toContain("无法连接服务器，请检查网络后重试。");
  });
});
