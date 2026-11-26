import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import type { Settings } from "@/domain/settings";
import { i18n } from "@/i18n";
import ProviderSettingsForm from "@/components/settings/ProviderSettingsForm.vue";
import ProxySettingsForm from "@/components/settings/ProxySettingsForm.vue";

vi.mock("@/api/settings", () => ({ updateSettings: vi.fn() }));

const settingsApi = await import("@/api/settings");

const settings: Settings = {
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

function mountForm() {
  const pinia = createPinia();
  setActivePinia(pinia);
  return mount(ProviderSettingsForm, {
    props: { settings },
    global: { plugins: [pinia, i18n] },
  });
}

function mountProxy() {
  const pinia = createPinia();
  setActivePinia(pinia);
  return mount(ProxySettingsForm, {
    props: { settings },
    global: { plugins: [pinia, i18n] },
  });
}

beforeEach(() => vi.clearAllMocks());

describe("provider settings", () => {
  it("never renders a configured secret and only sends the replacement", async () => {
    vi.mocked(settingsApi.updateSettings).mockResolvedValue({
      ...settings,
      tmdb: { ...settings.tmdb, api_key_configured: true },
    });
    const wrapper = mountForm();
    expect(wrapper.text()).toContain("已配置");
    expect(wrapper.find("[data-testid='tmdb-api-key-input']").exists()).toBe(false);

    await wrapper.get("[data-testid='tmdb-api-key-replace']").trigger("click");
    await wrapper.get("[data-testid='tmdb-api-key-input']").setValue("secret-value");
    await wrapper.get("[data-testid='providers-save']").trigger("click");
    await flushPromises();
    expect(settingsApi.updateSettings).toHaveBeenCalledWith({ tmdb_api_key: "secret-value" });
    expect(wrapper.html()).not.toContain("secret-value");
  });

  it("clears a configured secret with an empty string", async () => {
    vi.mocked(settingsApi.updateSettings).mockResolvedValue({
      ...settings,
      tmdb: { ...settings.tmdb, api_key_configured: false },
    });
    const wrapper = mountForm();
    await wrapper.get("[data-testid='tmdb-api-key-clear']").trigger("click");
    await wrapper.get("[data-testid='providers-save']").trigger("click");
    await flushPromises();
    expect(settingsApi.updateSettings).toHaveBeenCalledWith({ tmdb_api_key: "" });
  });

  it("sends changed non-secret fields and omits untouched ones", async () => {
    vi.mocked(settingsApi.updateSettings).mockResolvedValue(settings);
    const wrapper = mountForm();
    await wrapper.get("[data-testid='tmdb-language'] input").setValue("ja-JP");
    await wrapper.get("[data-testid='providers-save']").trigger("click");
    await flushPromises();
    expect(settingsApi.updateSettings).toHaveBeenCalledWith({ tmdb_language: "ja-JP" });
  });

  it("blocks an empty Bangumi User-Agent", async () => {
    const wrapper = mountForm();
    await wrapper.get("[data-testid='bangumi-user-agent'] input").setValue("   ");
    await wrapper.get("[data-testid='providers-save']").trigger("click");
    await flushPromises();
    expect(settingsApi.updateSettings).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("User-Agent");
  });

  it("shows a business error from the API", async () => {
    vi.mocked(settingsApi.updateSettings).mockRejectedValue(
      new AppError(49999, "代理地址无效", 400),
    );
    const wrapper = mountForm();
    await wrapper.get("[data-testid='tmdb-language'] input").setValue("ja-JP");
    await wrapper.get("[data-testid='providers-save']").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("代理地址无效");
  });

  it("keeps a dirty draft when settings refresh", async () => {
    const wrapper = mountForm();
    await wrapper.get("[data-testid='tmdb-language'] input").setValue("ja-JP");
    await wrapper.setProps({
      settings: {
        ...settings,
        bangumi: { ...settings.bangumi, user_agent: "other-agent" },
      },
    });
    await flushPromises();
    expect(
      (wrapper.get("[data-testid='tmdb-language'] input").element as HTMLInputElement).value,
    ).toBe("ja-JP");
  });

  it("refreshes a clean form when settings change", async () => {
    const wrapper = mountForm();
    await wrapper.setProps({
      settings: {
        ...settings,
        tmdb: { ...settings.tmdb, language: "ko-KR" },
      },
    });
    await flushPromises();
    expect(
      (wrapper.get("[data-testid='tmdb-language'] input").element as HTMLInputElement).value,
    ).toBe("ko-KR");
  });

  it("keeps a dirty proxy draft when settings refresh", async () => {
    const wrapper = mountProxy();
    await wrapper.get("[data-testid='no-proxy'] input").setValue("example.local");
    await wrapper.setProps({
      settings: {
        ...settings,
        tmdb: { ...settings.tmdb, language: "ko-KR" },
      },
    });
    await flushPromises();
    expect((wrapper.get("[data-testid='no-proxy'] input").element as HTMLInputElement).value).toBe(
      "example.local",
    );
  });
});
