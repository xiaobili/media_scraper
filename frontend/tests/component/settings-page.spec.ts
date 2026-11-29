import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { i18n } from "@/i18n";
import SettingsPage from "@/pages/SettingsPage.vue";
import { useSessionStore } from "@/stores/session";
import { useUiStore } from "@/stores/ui";

vi.mock("@/api/system", () => ({ getHealth: vi.fn() }));
vi.mock("@/api/auth", () => ({ getAuthStatus: vi.fn(), changePassword: vi.fn() }));
vi.mock("@/api/settings", () => ({ getSettings: vi.fn(), updateSettings: vi.fn() }));

const systemApi = await import("@/api/system");
const authApi = await import("@/api/auth");
const settingsApi = await import("@/api/settings");

const settings = {
  tmdb: {
    api_key_configured: true,
    bearer_token_configured: false,
    base_url: "https://api.themoviedb.org/3",
    language: "zh-CN",
    fallback_language: "en-US",
  },
  bangumi: {
    access_token_configured: false,
    user_agent: "media-scraper/0.1",
    base_url: "https://api.bgm.tv/v0",
  },
  proxy: { http_proxy_configured: false, no_proxy: "localhost" },
};

function mountPage() {
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", redirect: "/settings" },
      { path: "/settings", name: "settings", component: SettingsPage },
    ],
  });
  return mount(SettingsPage, {
    global: {
      plugins: [
        pinia,
        i18n,
        router,
        [
          VueQueryPlugin,
          { queryClient: new QueryClient({ defaultOptions: { queries: { retry: false } } }) },
        ],
      ],
    },
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(systemApi.getHealth).mockResolvedValue({ status: "ok", database: "ok" });
  vi.mocked(authApi.getAuthStatus).mockResolvedValue({
    setup_required: false,
    auth_disabled: false,
    version: "0.1.0",
  });
  vi.mocked(settingsApi.getSettings).mockResolvedValue(settings);
});

describe("settings page", () => {
  it("uses an in-page anchor nav instead of a sidebar", () => {
    const wrapper = mountPage();
    expect(wrapper.find('[data-testid="settings-nav"]').exists()).toBe(true);
    expect(wrapper.find(".sidebar").exists()).toBe(false);
  });

  it("renders every section with the current user and version", async () => {
    const wrapper = mountPage();
    const session = useSessionStore();
    session.applyAuth({
      user: { id: 1, username: "admin", created_at_ms: 1 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
    await flushPromises();
    expect(wrapper.get("[data-testid='settings-account']").text()).toContain("admin");
    expect(wrapper.get("[data-testid='settings-system']").text()).toContain("0.1.0");
    for (const id of ["providers", "proxy", "cache", "appearance", "about"]) {
      expect(wrapper.find(`[data-testid='settings-${id}']`).exists()).toBe(true);
    }
  });

  it("shows the auth-disabled warning", async () => {
    vi.mocked(authApi.getAuthStatus).mockResolvedValue({
      setup_required: false,
      auth_disabled: true,
      version: "0.1.0",
    });
    const wrapper = mountPage();
    await flushPromises();
    expect(wrapper.text()).toContain("鉴权已关闭");
  });

  it("shows the degraded database state", async () => {
    vi.mocked(systemApi.getHealth).mockResolvedValue({
      status: "degraded",
      database: "unavailable",
    });
    const wrapper = mountPage();
    await flushPromises();
    expect(wrapper.get("[data-testid='settings-health']").text()).toContain("不可用");
  });

  it("changes the theme and density through the ui store", async () => {
    const wrapper = mountPage();
    const ui = useUiStore();
    await wrapper.get("[data-testid='theme-dark']").setValue();
    expect(ui.themePreference).toBe("dark");
    await wrapper.get("[data-testid='density-comfortable']").setValue();
    expect(ui.density).toBe("comfortable");
  });

  it("validates password change before calling the API", async () => {
    const wrapper = mountPage();
    await wrapper.get("[data-testid='password-current'] input").setValue("old-password");
    await wrapper.get("[data-testid='password-new'] input").setValue("short");
    await wrapper.get("[data-testid='password-confirm'] input").setValue("short");
    await wrapper.get("[data-testid='password-submit']").trigger("click");
    expect(wrapper.text()).toContain("至少需要 8 个字符");
    expect(authApi.changePassword).not.toHaveBeenCalled();

    await wrapper.get("[data-testid='password-new'] input").setValue("new-password");
    await wrapper.get("[data-testid='password-confirm'] input").setValue("different");
    await wrapper.get("[data-testid='password-submit']").trigger("click");
    expect(wrapper.text()).toContain("两次输入的密码不一致");
    expect(authApi.changePassword).not.toHaveBeenCalled();
  });

  it("calls changePassword and shows success", async () => {
    vi.mocked(authApi.changePassword).mockResolvedValue(undefined);
    const wrapper = mountPage();
    await wrapper.get("[data-testid='password-current'] input").setValue("old-password");
    await wrapper.get("[data-testid='password-new'] input").setValue("new-password");
    await wrapper.get("[data-testid='password-confirm'] input").setValue("new-password");
    await wrapper.get("[data-testid='password-submit']").trigger("click");
    await flushPromises();
    expect(authApi.changePassword).toHaveBeenCalledWith("old-password", "new-password");
    expect(wrapper.text()).toContain("密码已修改");
  });

  it("shows loading while settings are pending", async () => {
    vi.mocked(settingsApi.getSettings).mockReturnValue(new Promise(() => {}));
    const wrapper = mountPage();
    await flushPromises();
    expect(wrapper.get("[data-testid='settings-providers']").text()).toContain("正在加载设置");
  });

  it("shows an error state with retry when settings fail", async () => {
    vi.mocked(settingsApi.getSettings).mockRejectedValue(new AppError(49999, "设置读取失败", 500));
    const wrapper = mountPage();
    await flushPromises();
    const providers = wrapper.get("[data-testid='settings-providers']");
    expect(providers.text()).toContain("设置读取失败");
    expect(providers.text()).toContain("重试");
  });
});
