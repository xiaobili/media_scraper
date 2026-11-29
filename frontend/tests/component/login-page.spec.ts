import { mount, flushPromises } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { i18n } from "@/i18n";
import LoginPage from "@/pages/LoginPage.vue";
import { RATE_LIMIT_COOLDOWN_MS } from "@/pages/login-rate-limit";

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
      { path: "/login", name: "login", component: LoginPage },
      { path: "/", name: "dashboard", component: { template: "<div />" } },
      { path: "/setup", name: "setup", component: { template: "<div />" } },
    ],
  });
}

async function mountLogin() {
  const router = makeRouter();
  await router.push("/login");
  await router.isReady();
  const wrapper = mount(LoginPage, {
    global: { plugins: [i18n, router, createPinia()] },
  });
  return { wrapper, router };
}

describe("LoginPage", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it("renders the console auth panel", async () => {
    const { wrapper } = await mountLogin();
    expect(wrapper.find('[data-testid="auth-panel"]').exists()).toBe(true);
    expect(wrapper.get('button[type="submit"]').classes()).toContain("btn-primary");
  });

  it("validates required fields before calling the API", async () => {
    const { wrapper } = await mountLogin();
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(wrapper.text()).toContain("请输入用户名");
    expect(wrapper.text()).toContain("请输入密码");
    expect(authApi.login).not.toHaveBeenCalled();
  });

  it("shows the backend message for invalid credentials", async () => {
    vi.mocked(authApi.login).mockRejectedValue(new AppError(40101, "用户名或密码错误", 401));
    const { wrapper } = await mountLogin();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("wrong-password");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(wrapper.get('[role="alert"]').text()).toContain("用户名或密码错误");
  });

  it("navigates to a safe returnTo after login", async () => {
    vi.mocked(authApi.login).mockResolvedValue({
      user: { id: 1, username: "admin", created_at_ms: 0 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
    const router = makeRouter();
    await router.push({ name: "login", query: { returnTo: "/?tab=x" } });
    await router.isReady();
    const wrapper = mount(LoginPage, { global: { plugins: [i18n, router, createPinia()] } });

    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("password123");
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(router.currentRoute.value.fullPath).toBe("/?tab=x");
  });

  it("disables submit during a 429 cooldown and re-enables it afterwards", async () => {
    vi.useFakeTimers();
    vi.mocked(authApi.login).mockRejectedValue(new AppError(42901, "请求过于频繁", 429));
    const { wrapper } = await mountLogin();
    await wrapper.get("#username").setValue("admin");
    await wrapper.get("#password").setValue("password123");
    await wrapper.get("form").trigger("submit");
    await vi.advanceTimersByTimeAsync(0);

    expect(wrapper.text()).toContain("登录尝试过于频繁");
    expect(wrapper.get('button[type="submit"]').attributes("disabled")).toBeDefined();

    await vi.advanceTimersByTimeAsync(RATE_LIMIT_COOLDOWN_MS + 1000);
    expect(wrapper.get('button[type="submit"]').attributes("disabled")).toBeUndefined();
  });
});
