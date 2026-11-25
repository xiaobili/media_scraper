import { mount, flushPromises } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { i18n } from "@/i18n";
import SetupPage from "@/pages/SetupPage.vue";
import { installGuards } from "@/router/guards";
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
      {
        path: "/setup",
        name: "setup",
        component: SetupPage,
        meta: { public: true, titleKey: "auth.setupTitle" },
      },
      {
        path: "/login",
        name: "login",
        component: { template: "<div>登录页</div>" },
        meta: { public: true, titleKey: "auth.loginTitle" },
      },
      { path: "/", name: "dashboard", component: { template: "<div />" } },
    ],
  });
}

describe("SetupPage with real guards", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("lands on login when setup returns 409 instead of bouncing back to setup", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(new AppError(40101, "未登录", 401));
    vi.mocked(authApi.getAuthStatus).mockResolvedValue({
      setup_required: true,
      auth_disabled: false,
      version: "0.1.0",
    });
    vi.mocked(authApi.setup).mockRejectedValue(new AppError(40901, "系统已初始化", 409));

    const router = makeRouter();
    const pinia = createPinia();
    setActivePinia(pinia);
    const session = useSessionStore(pinia);
    installGuards(router, session);
    await router.push("/setup");
    await router.isReady();

    expect(session.mode).toBe("setup");

    const wrapper = mount(SetupPage, { global: { plugins: [i18n, router, pinia] } });
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("password123");
    await wrapper.get("#confirmPassword").setValue("password123");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.initialized).toBe("1");
  });
});
