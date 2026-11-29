import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { i18n } from "@/i18n";
import CacheSettings from "@/components/settings/CacheSettings.vue";

vi.mock("@/api/cache", () => ({ clearProviderCache: vi.fn() }));

const cacheApi = await import("@/api/cache");

function mountCache() {
  const pinia = createPinia();
  setActivePinia(pinia);
  return mount(CacheSettings, { global: { plugins: [pinia, i18n] } });
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(cacheApi.clearProviderCache).mockResolvedValue(12);
});

describe("cache settings", () => {
  it("clears all providers by default and shows the count", async () => {
    const wrapper = mountCache();
    expect(wrapper.find(".select").exists()).toBe(true);
    await wrapper.get("[data-testid='cache-clear']").trigger("click");
    await flushPromises();
    expect(cacheApi.clearProviderCache).toHaveBeenCalledWith(undefined);
    expect(wrapper.text()).toContain("已清理 12 条缓存");
  });

  it("clears the selected provider", async () => {
    const wrapper = mountCache();
    await wrapper.get("[data-testid='cache-provider']").setValue("tmdb");
    await wrapper.get("[data-testid='cache-clear']").trigger("click");
    await flushPromises();
    expect(cacheApi.clearProviderCache).toHaveBeenCalledWith("tmdb");
  });

  it("shows a business error", async () => {
    vi.mocked(cacheApi.clearProviderCache).mockRejectedValue(
      new AppError(49999, "缓存清理失败", 500),
    );
    const wrapper = mountCache();
    await wrapper.get("[data-testid='cache-clear']").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("缓存清理失败");
  });

  it("disables the button while clearing", async () => {
    let resolve: (value: number) => void = () => {};
    vi.mocked(cacheApi.clearProviderCache).mockReturnValue(
      new Promise<number>((done) => {
        resolve = done;
      }),
    );
    const wrapper = mountCache();
    await wrapper.get("[data-testid='cache-clear']").trigger("click");
    expect(wrapper.get("[data-testid='cache-clear']").attributes("disabled")).toBeDefined();
    resolve(5);
    await flushPromises();
    expect(wrapper.get("[data-testid='cache-clear']").attributes("disabled")).toBeUndefined();
  });
});
