import { mount, flushPromises } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { i18n } from "@/i18n";
import SetupPage from "@/pages/SetupPage.vue";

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
      { path: "/setup", name: "setup", component: SetupPage },
      { path: "/login", name: "login", component: { template: "<div />" } },
      { path: "/", name: "dashboard", component: { template: "<div />" } },
    ],
  });
}

async function mountSetup() {
  const router = makeRouter();
  await router.push("/setup");
  await router.isReady();
  const wrapper = mount(SetupPage, { global: { plugins: [i18n, router, createPinia()] } });
  return { wrapper, router };
}

describe("SetupPage", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it("always shows the secret key warning", async () => {
    const { wrapper } = await mountSetup();
    expect(wrapper.text()).toContain("请备份 data/secret.key 或 MS_APP_SECRET");
  });

  it("rejects a short password and a mismatch without calling the API", async () => {
    const { wrapper } = await mountSetup();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("short");
    await wrapper.get("#confirmPassword").setValue("different");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(wrapper.text()).toContain("密码至少需要 8 个字符");
    expect(wrapper.text()).toContain("两次输入的密码不一致");
    expect(authApi.setup).not.toHaveBeenCalled();
  });

  it("creates the admin and enters the app", async () => {
    vi.mocked(authApi.setup).mockResolvedValue({
      user: { id: 1, username: "admin", created_at_ms: 0 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
    const { wrapper, router } = await mountSetup();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("password123");
    await wrapper.get("#confirmPassword").setValue("password123");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("dashboard");
  });

  it("redirects to login when the system is already initialized", async () => {
    vi.mocked(authApi.setup).mockRejectedValue(new AppError(40901, "系统已初始化", 409));
    const { wrapper, router } = await mountSetup();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("password123");
    await wrapper.get("#confirmPassword").setValue("password123");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.initialized).toBe("1");
  });
});
