import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { i18n } from "@/i18n";
import type { Library } from "@/domain/library";
import ReviewEntryPage from "@/pages/ReviewEntryPage.vue";
import { rememberReviewLibrary } from "@/lib/review-entry";

vi.mock("@/api/libraries", () => ({ listLibraries: vi.fn() }));
const librariesApi = await import("@/api/libraries");

const library = {
  id: 3,
  name: "剧集库",
  endpoint_id: 1,
  root_path: "/tv",
  media_type: "tv",
  default_provider: "tmdb",
  provider_fallback: [],
  language: "zh-CN",
  exclusions: {},
  templates: {},
  scan_schedule: null,
  auto_execute: false,
  writable: true,
  effective_writable: true,
  read_only_reason: null,
  stats: { series: 2, episodes: 2, unrecognized: 0, review_pending: 5, missing_files: 0 },
  last_scan_at_ms: null,
  created_at_ms: 1,
  updated_at_ms: 1,
  execution_concurrency: 4,
  write_options: {
    nfo: true,
    images: {
      enabled: true,
      poster: true,
      fanart: true,
      season_poster: true,
      thumb: true,
    },
  },
} satisfies Library;

async function mountEntry() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/review", name: "reviewEntry", component: ReviewEntryPage },
      { path: "/libraries/:id/review", name: "review", component: { template: "<div />" } },
      { path: "/libraries/new", name: "libraryNew", component: { template: "<div />" } },
    ],
  });
  await router.push("/review");
  await router.isReady();
  const pinia = createPinia();
  setActivePinia(pinia);
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const plugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(ReviewEntryPage, {
    global: { plugins: [i18n, pinia, router, plugin] },
  });
  await flushPromises();
  return { wrapper, router };
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  vi.mocked(librariesApi.listLibraries).mockResolvedValue([library]);
});

describe("ReviewEntryPage", () => {
  it("lists libraries with their pending count", async () => {
    const { wrapper, router } = await mountEntry();
    expect(wrapper.text()).toContain("剧集库");
    expect(wrapper.text()).toContain("5");
    await wrapper.get("[data-testid='review-library-3']").trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("review");
  });

  it("redirects to the remembered library", async () => {
    rememberReviewLibrary(3);
    const { router } = await mountEntry();
    expect(router.currentRoute.value.name).toBe("review");
    expect(router.currentRoute.value.params.id).toBe("3");
  });
});
