import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import type { Library } from "@/domain/library";
import type { Candidate, Series } from "@/domain/series";
import type { Task } from "@/domain/task";
import { i18n } from "@/i18n";
import ReviewPage from "@/pages/ReviewPage.vue";
import { installMatchMedia } from "../setup";

vi.mock("@/api/libraries", () => ({ getLibrary: vi.fn(), listLibraries: vi.fn() }));
vi.mock("@/api/series", () => ({
  listSeries: vi.fn(),
  getSeries: vi.fn(),
  listSeriesFiles: vi.fn(),
  listCandidates: vi.fn(),
  matchSeries: vi.fn(),
  clearSeriesMatch: vi.fn(),
  scrapeSeries: vi.fn(),
  matchLibrary: vi.fn(),
  ignoreSeries: vi.fn(),
  unignoreSeries: vi.fn(),
}));

const librariesApi = await import("@/api/libraries");
const seriesApi = await import("@/api/series");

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
  stats: { series: 2, episodes: 2, unrecognized: 0, review_pending: 2, missing_files: 0 },
  last_scan_at_ms: null,
  created_at_ms: 1,
  updated_at_ms: 1,
} satisfies Library;

const low = {
  id: 2,
  library_id: 3,
  folder_path: "/tv/A",
  parsed_title: "A",
  parsed_year: null,
  media_type: "tv",
  provider: "tmdb",
  provider_subject_id: "100",
  match_state: "low_confidence",
  confidence: 0.62,
  locked: false,
  title: null,
  original_title: null,
  overview: null,
  premiered_date: null,
  status: null,
  rating: null,
  votes: null,
  genres: [],
  studios: [],
  external_ids: {},
  poster_url: null,
  fanart_url: null,
  total_seasons: null,
  total_episodes: null,
  last_scraped_at_ms: null,
  seasons: [],
} satisfies Series;

const high = {
  ...low,
  id: 1,
  parsed_title: "B",
  confidence: 0.91,
  match_state: "matched",
} satisfies Series;

async function mountPage(
  path = "/libraries/3/review?state=unmatched&page=1&page_size=50",
  options: { wide?: boolean } = {},
) {
  installMatchMedia(true, (query) => options.wide !== false && query.includes("min-width: 1280px"));
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/libraries/3/review", name: "review", component: ReviewPage },
      { path: "/libraries/3", name: "libraryDetail", component: { template: "<div />" } },
    ],
  });
  await router.push(path);
  await router.isReady();
  const pinia = createPinia();
  setActivePinia(pinia);
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(ReviewPage, {
    global: { plugins: [i18n, pinia, router, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, router, queryClient };
}

beforeEach(() => {
  vi.clearAllMocks();
  document.body.innerHTML = "";
  vi.mocked(librariesApi.getLibrary).mockResolvedValue(library);
  vi.mocked(seriesApi.listSeries).mockImplementation(async (_id, filters) => {
    if (filters?.page_size === 1) {
      return {
        items: [],
        total: filters.state === "low_confidence" ? 6 : 12,
        page: 1,
        page_size: 1,
      };
    }
    return { items: [low, high], total: 2, page: 1, page_size: 50 };
  });
  vi.mocked(seriesApi.getSeries).mockResolvedValue(low);
  vi.mocked(seriesApi.listSeriesFiles).mockResolvedValue([]);
});

describe("ReviewPage shell", () => {
  it("restores filters from the URL and renders the queue and detail", async () => {
    const { wrapper } = await mountPage(
      "/libraries/3/review?state=unmatched&page=1&page_size=50&series=2",
    );
    expect(wrapper.text()).toContain("剧集库");
    expect(wrapper.findAll("[data-testid^='series-row-']")).toHaveLength(2);
    expect(wrapper.text()).toContain("解析");
    expect(wrapper.get("[data-testid='review-state-low_confidence']").text()).toContain("6");
  });

  it("selects a series without losing the filter", async () => {
    const { wrapper, router } = await mountPage();
    await wrapper.get("[data-testid='series-row-2']").trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.query).toMatchObject({
      state: "unmatched",
      page: "1",
      page_size: "50",
      series: "2",
    });
  });

  it("resets page and selection when the state changes", async () => {
    const { wrapper, router } = await mountPage(
      "/libraries/3/review?state=unmatched&page=2&series=2",
    );
    await wrapper.get("[data-testid='review-state-locked']").trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.query).toMatchObject({ state: "locked", page: "1" });
    expect(router.currentRoute.value.query.series).toBeUndefined();
  });

  it("switches back to the queue on mobile", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    expect(wrapper.get("[data-testid='review-root']").classes()).toContain("review--detail-open");
    await wrapper.get("[data-testid='review-mobile-back']").trigger("click");
    expect(wrapper.get("[data-testid='review-root']").classes()).not.toContain(
      "review--detail-open",
    );
  });

  it("shows the read-only reason but keeps review actions enabled", async () => {
    vi.mocked(librariesApi.getLibrary).mockResolvedValue({
      ...library,
      writable: false,
      effective_writable: false,
      read_only_reason: "驱动只读",
    });
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    expect(wrapper.text()).toContain("只读");
    expect(wrapper.text()).toContain("驱动只读");
    expect(wrapper.get("[data-testid='detail-scrape']").attributes("disabled")).toBeUndefined();
  });
});
