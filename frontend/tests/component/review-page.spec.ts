import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import type { Library } from "@/domain/library";
import type { Candidate, Series } from "@/domain/series";
import type { Task } from "@/domain/task";
import { i18n } from "@/i18n";
import ReviewPage from "@/pages/ReviewPage.vue";
import { installMatchMedia } from "../setup";

vi.mock("@/api/libraries", () => ({
  getLibrary: vi.fn(),
  listLibraries: vi.fn(),
  createStrmPlan: vi.fn(),
}));
vi.mock("@/api/plans", () => ({ createPlan: vi.fn() }));
vi.mock("@/api/tasks", () => ({ getTask: vi.fn() }));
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
const plansApi = await import("@/api/plans");
const tasksApi = await import("@/api/tasks");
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
  strm: {
    mode: "local_mirror",
    endpoint_id: 2,
    root_path: "/mirror/tv",
    write_options: {
      nfo: true,
      poster: true,
      fanart: false,
      season_poster: false,
      thumb: false,
    },
    artifact_count: 0,
    destination_writable: true,
  },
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

const locked = {
  ...high,
  id: 3,
  parsed_title: "C",
  match_state: "locked",
  locked: true,
} satisfies Series;

const planTask: Task = {
  id: 9,
  type: "plan",
  library_id: 3,
  plan_id: null,
  retry_of_task_id: null,
  status: "failed",
  progress: 0,
  counts: {},
  params: { mode: "rename_in_place" },
  result: null,
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at_ms: 1,
  started_at_ms: null,
  finished_at_ms: null,
};

async function mountPage(
  path = "/libraries/3/review?state=unmatched&page=1&page_size=50",
  options: { wide?: boolean } = {},
) {
  installMatchMedia(true, (query) => options.wide !== false && query.includes("min-width: 1024px"));
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/libraries/:id/review", name: "review", component: ReviewPage },
      { path: "/libraries/:id", name: "libraryDetail", component: { template: "<div />" } },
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
  vi.mocked(plansApi.createPlan).mockResolvedValue(planTask);
  vi.mocked(librariesApi.createStrmPlan).mockResolvedValue(planTask);
  vi.mocked(tasksApi.getTask).mockResolvedValue(planTask);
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
  it("keeps candidates inside the detail rail", async () => {
    const { wrapper } = await mountPage(
      "/libraries/3/review?state=unmatched&page=1&page_size=50&series=2",
    );
    const detail = wrapper.get('[data-testid="review-detail"]');
    expect(detail.find('[data-testid="candidate-query"]').exists()).toBe(true);
    expect(detail.find('[data-testid="detail-tab-seasons"]').exists()).toBe(true);
    expect(detail.find('[data-testid="detail-tab-files"]').exists()).toBe(true);
  });

  it("renders the review KPI strip from real counts", async () => {
    const { wrapper } = await mountPage();

    expect(wrapper.get('[data-testid="review-kpi-unmatched"]').text()).toContain("12");
    expect(wrapper.findAll('[data-testid^="review-kpi-"]')).toHaveLength(5);
    expect(wrapper.find(".review__grid").exists()).toBe(true);
  });

  it("renders daisyUI state filter buttons", async () => {
    const { wrapper } = await mountPage();
    const filter = wrapper.get(".review-state-filter");
    const buttons = filter.findAll("button");
    expect(buttons.length).toBeGreaterThan(0);
    expect(buttons[0]!.classes()).toContain("btn");
  });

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

  it("creates a scoped plan from shared selection using only eligible series", async () => {
    vi.mocked(seriesApi.listSeries).mockImplementation(async (_id, filters) => {
      if (filters?.page_size === 1) {
        return { items: [], total: 0, page: 1, page_size: 1 };
      }
      return { items: [low, high, locked], total: 3, page: 1, page_size: 50 };
    });
    const { wrapper } = await mountPage();
    expect(wrapper.findAll("input[type='checkbox']")).toHaveLength(3);
    await wrapper.get("[data-testid='series-select-1']").setValue(true);
    await wrapper.get("[data-testid='series-select-2']").setValue(true);
    await wrapper.get("[data-testid='series-select-3']").setValue(true);
    await wrapper.get("[data-testid='selection-generate-plan']").trigger("click");
    await flushPromises();
    expect(document.body.textContent).toContain("已选 3 部剧集");
    expect(document.body.textContent).toContain("计划包含 2 部");
    document
      .querySelector<HTMLFormElement>("[data-testid='plan-create-form']")
      ?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await flushPromises();

    expect(plansApi.createPlan).toHaveBeenCalledWith(3, "rename_in_place", [1, 3]);
  });

  it("creates a strm plan from only the checked eligible series", async () => {
    vi.mocked(seriesApi.listSeries).mockImplementation(async (_id, filters) => {
      if (filters?.page_size === 1) {
        return { items: [], total: 0, page: 1, page_size: 1 };
      }
      return { items: [low, high, locked], total: 3, page: 1, page_size: 50 };
    });
    const { wrapper } = await mountPage();
    // 只勾选其中一部，库里还有另外两部未勾选。
    await wrapper.get("[data-testid='series-select-3']").setValue(true);

    await wrapper.get("[data-testid='selection-generate-strm-plan']").trigger("click");
    await flushPromises();

    expect(librariesApi.createStrmPlan).toHaveBeenCalledWith(3, [3]);
  });

  it("disables the strm plan action when the library has no strm config", async () => {
    vi.mocked(librariesApi.getLibrary).mockResolvedValue({
      ...library,
      strm: null,
    });
    const { wrapper } = await mountPage();
    await wrapper.get("[data-testid='series-select-1']").setValue(true);

    const button = wrapper.get("[data-testid='selection-generate-strm-plan']");
    expect(button.attributes("disabled")).toBeDefined();
    expect(button.attributes("title")).toContain("配置");
  });

  it("shows the movie-library unsupported reason for the strm action", async () => {
    vi.mocked(librariesApi.getLibrary).mockResolvedValue({
      ...library,
      media_type: "movie",
      strm: null,
    });
    const { wrapper } = await mountPage();
    await wrapper.get("[data-testid='series-select-1']").setValue(true);

    const button = wrapper.get("[data-testid='selection-generate-strm-plan']");
    expect(button.attributes("disabled")).toBeDefined();
    expect(button.attributes("title")).toContain("不支持");
  });

  it("disables plan creation when shared selection has no eligible series", async () => {
    const { wrapper } = await mountPage();
    await wrapper.get("[data-testid='series-select-2']").setValue(true);

    expect(
      wrapper.get("[data-testid='selection-generate-plan']").attributes("disabled"),
    ).toBeDefined();
  });

  it("keeps plan creation available and disables batch above 20 selections", async () => {
    const seriesItems = Array.from({ length: 21 }, (_, index) => ({
      ...high,
      id: index + 1,
      parsed_title: `Series ${index + 1}`,
    }));
    vi.mocked(seriesApi.listSeries).mockImplementation(async (_id, filters) => {
      if (filters?.page_size === 1) {
        return { items: [], total: 0, page: 1, page_size: 1 };
      }
      return { items: seriesItems, total: 21, page: 1, page_size: 50 };
    });
    const { wrapper } = await mountPage();
    for (const item of seriesItems) {
      await wrapper.get(`[data-testid='series-select-${item.id}']`).setValue(true);
    }

    expect(wrapper.get("[data-testid='batch-start']").attributes("disabled")).toBeDefined();
    expect(
      wrapper.get("[data-testid='selection-generate-plan']").attributes("disabled"),
    ).toBeUndefined();
    expect(wrapper.text()).toContain("已选 21 部剧集");
  });

  it("enables lock-and-scrape for exactly 20 selected series", async () => {
    const seriesItems = Array.from({ length: 20 }, (_, index) => ({
      ...high,
      id: index + 1,
      parsed_title: `Series ${index + 1}`,
    }));
    vi.mocked(seriesApi.listSeries).mockImplementation(async (_id, filters) => {
      if (filters?.page_size === 1) {
        return { items: [], total: 0, page: 1, page_size: 1 };
      }
      return { items: seriesItems, total: 20, page: 1, page_size: 50 };
    });
    const { wrapper } = await mountPage();
    for (const item of seriesItems) {
      await wrapper.get(`[data-testid='series-select-${item.id}']`).setValue(true);
    }

    expect(wrapper.get("[data-testid='batch-start']").attributes("disabled")).toBeUndefined();
  });

  it("creates a plan for the focused series from its detail action", async () => {
    vi.mocked(seriesApi.getSeries).mockResolvedValue(high);
    const { wrapper } = await mountPage(
      "/libraries/3/review?state=matched&page=1&page_size=50&series=2",
    );
    await wrapper.get("[data-testid='detail-generate-plan']").trigger("click");
    await flushPromises();
    expect(document.body.textContent).toContain("仅为选中的 1 部剧集生成计划");
    document
      .querySelector<HTMLFormElement>("[data-testid='plan-create-form']")
      ?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await flushPromises();
    expect(plansApi.createPlan).toHaveBeenCalledWith(3, "rename_in_place", [2]);
  });

  it("retains shared selection across pages and filters", async () => {
    vi.mocked(seriesApi.listSeries).mockImplementation(async (_id, filters) => {
      if (filters?.page_size === 1) {
        return { items: [], total: 0, page: 1, page_size: 1 };
      }
      return {
        items: filters?.page === 2 ? [locked] : [high],
        total: 100,
        page: filters?.page ?? 1,
        page_size: 50,
      };
    });
    const { wrapper } = await mountPage();
    await wrapper.get("[data-testid='series-select-1']").setValue(true);
    await wrapper.get("[data-testid='review-next']").trigger("click");
    await flushPromises();

    expect(wrapper.get("[data-testid='review-selection-strip']").text()).toContain("已选 1 部剧集");
    expect(wrapper.find("[data-testid='series-select-1']").exists()).toBe(false);
    await wrapper.get("[data-testid='review-state-locked']").trigger("click");
    await flushPromises();
    expect(wrapper.get("[data-testid='review-selection-strip']").text()).toContain("已选 1 部剧集");
    expect(
      (wrapper.get("[data-testid='series-select-1']").element as HTMLInputElement).checked,
    ).toBe(true);
    await wrapper.get("[data-testid='selection-clear']").trigger("click");
    expect(wrapper.find("[data-testid='review-selection-strip']").exists()).toBe(false);
  });

  it("starts batch with selected series from prior pages", async () => {
    vi.mocked(seriesApi.listSeries).mockImplementation(async (_id, filters) => {
      if (filters?.page_size === 1) {
        return { items: [], total: 0, page: 1, page_size: 1 };
      }
      return {
        items: filters?.page === 2 ? [locked] : [high],
        total: 100,
        page: filters?.page ?? 1,
        page_size: 50,
      };
    });
    const { wrapper } = await mountPage();
    await wrapper.get("[data-testid='series-select-1']").setValue(true);
    await wrapper.get("[data-testid='review-next']").trigger("click");
    await flushPromises();
    vi.mocked(seriesApi.matchSeries).mockResolvedValue({
      ...high,
      match_state: "locked",
      locked: true,
    });
    vi.mocked(seriesApi.scrapeSeries).mockResolvedValue(task);

    await wrapper.get("[data-testid='batch-start']").trigger("click");
    await flushPromises();

    expect(seriesApi.matchSeries).toHaveBeenCalledWith(1, {
      provider: "tmdb",
      subject_id: "100",
      lock: true,
    });
    expect(seriesApi.scrapeSeries).toHaveBeenCalledWith(1, {});
  });
});

const candidate: Candidate = {
  provider: "tmdb",
  subject_id: "100",
  media_type: "tv",
  title: "Show",
  original_title: null,
  year: 2020,
  poster_url: null,
  overview: null,
  total_episodes: 10,
  popularity: 12,
  vote_average: 8.1,
  confidence: 0.94,
};

const task: Task = {
  id: 9,
  type: "scrape",
  status: "pending",
  progress: 0,
  counts: {},
  library_id: 3,
  plan_id: null,
  retry_of_task_id: null,
  params: {},
  result: null,
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at_ms: 1,
  started_at_ms: null,
  finished_at_ms: null,
};

function pressKey(key: string): void {
  window.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
}

describe("ReviewPage candidates and keyboard", () => {
  it("does not request candidates until the user searches", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    expect(seriesApi.listCandidates).not.toHaveBeenCalled();
    await wrapper.get("[data-testid='candidate-query'] input").setValue("Show");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    await flushPromises();
    expect(seriesApi.listCandidates).toHaveBeenCalledWith(
      2,
      { query: "Show", provider: undefined },
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
  });

  it("locks a candidate and invalidates the series cache", async () => {
    const { wrapper, queryClient } = await mountPage("/libraries/3/review?series=2");
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");
    vi.mocked(seriesApi.listCandidates).mockResolvedValue([candidate]);
    await wrapper.get("[data-testid='candidate-query'] input").setValue("Show");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    await flushPromises();
    vi.mocked(seriesApi.matchSeries).mockResolvedValue({
      ...low,
      match_state: "locked",
      locked: true,
    });
    await wrapper.get("[data-testid='candidate-lock-100']").trigger("click");
    await flushPromises();
    expect(seriesApi.matchSeries).toHaveBeenCalledWith(2, {
      provider: "tmdb",
      subject_id: "100",
      lock: true,
    });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.seriesRoot });
  });

  it("keeps the lock when scraping fails after lock-and-scrape", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    vi.mocked(seriesApi.listCandidates).mockResolvedValue([candidate]);
    vi.mocked(seriesApi.matchSeries).mockResolvedValue({
      ...low,
      match_state: "locked",
      locked: true,
    });
    vi.mocked(seriesApi.scrapeSeries).mockRejectedValue(
      new AppError(42201, "元数据源返回错误", 422),
    );
    await wrapper.get("[data-testid='candidate-query'] input").setValue("Show");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    await flushPromises();
    await wrapper.get("[data-testid='candidate-lock-scrape-100']").trigger("click");
    await flushPromises();
    expect(seriesApi.matchSeries).toHaveBeenCalled();
    expect(wrapper.text()).toContain("42201");
    expect(wrapper.text()).toContain("元数据源返回错误");
  });

  it("clears the match after confirmation", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    await wrapper.get("[data-testid='detail-clear']").trigger("click");
    const confirm = document.querySelector<HTMLButtonElement>("[data-testid='confirm-clear']");
    expect(confirm).not.toBeNull();
    confirm!.click();
    await flushPromises();
    expect(seriesApi.clearSeriesMatch).toHaveBeenCalledWith(2);
  });

  it("locks the first candidate with L and scrapes with S", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    vi.mocked(seriesApi.listCandidates).mockResolvedValue([candidate]);
    await wrapper.get("[data-testid='candidate-query'] input").setValue("Show");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    await flushPromises();
    vi.mocked(seriesApi.matchSeries).mockResolvedValue({
      ...low,
      match_state: "locked",
      locked: true,
    });
    pressKey("l");
    await flushPromises();
    expect(seriesApi.matchSeries).toHaveBeenCalled();
    vi.mocked(seriesApi.scrapeSeries).mockResolvedValue(task);
    pressKey("s");
    await flushPromises();
    expect(seriesApi.scrapeSeries).toHaveBeenCalledWith(2, {});
  });

  it("ignores J/K/L/S while typing", async () => {
    const { wrapper } = await mountPage();
    const input = wrapper.get("[data-testid='review-search'] input");
    await input.trigger("keydown", { key: "j" });
    expect(seriesApi.matchSeries).not.toHaveBeenCalled();
    expect(seriesApi.scrapeSeries).not.toHaveBeenCalled();
  });

  it("moves selection with J and K and updates the URL", async () => {
    const { router } = await mountPage();
    // low_confidence 排在前：当前页顺序为 low(id 2) → high(id 1)。
    pressKey("j");
    await flushPromises();
    expect(router.currentRoute.value.query.series).toBe("2");
    pressKey("j");
    await flushPromises();
    expect(router.currentRoute.value.query.series).toBe("1");
    pressKey("k");
    await flushPromises();
    expect(router.currentRoute.value.query.series).toBe("2");
  });

  it("focuses the queue search with / and closes the candidate drawer with Esc", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2", { wide: false });
    await wrapper.get("[data-testid='detail-candidates']").trigger("click");
    expect(document.querySelector("[data-testid='candidate-drawer']")).not.toBeNull();
    pressKey("Escape");
    await flushPromises();
    expect(document.querySelector("[data-testid='candidate-drawer']")).toBeNull();
    pressKey("/");
    await flushPromises();
    expect(document.activeElement).toBe(wrapper.get("[data-testid='review-search'] input").element);
  });
});

describe("ReviewPage batch and auto-match", () => {
  it("selects up to 20 series and starts a serial batch", async () => {
    const { wrapper } = await mountPage();
    await wrapper.get("[data-testid='series-select-1']").setValue(true);
    await wrapper.get("[data-testid='series-select-2']").setValue(true);
    expect(wrapper.text()).toContain("已选 2 部剧集");
    vi.mocked(seriesApi.matchSeries).mockResolvedValue({
      ...high,
      locked: true,
      match_state: "locked",
    });
    vi.mocked(seriesApi.scrapeSeries).mockResolvedValue(task);
    await wrapper.get("[data-testid='batch-start']").trigger("click");
    await flushPromises();
    expect(seriesApi.matchSeries).toHaveBeenCalledTimes(2);
    expect(seriesApi.scrapeSeries).toHaveBeenCalledTimes(2);
  });

  it("confirms and starts whole-library auto-match", async () => {
    const { wrapper } = await mountPage();
    await wrapper.get("[data-testid='review-auto-match']").trigger("click");
    expect(document.body.textContent).toContain("已锁定的不会被覆盖");
    vi.mocked(seriesApi.matchLibrary).mockResolvedValue(task);
    const confirm = document.querySelector<HTMLButtonElement>("[data-testid='confirm-auto-match']");
    expect(confirm).not.toBeNull();
    confirm!.click();
    await flushPromises();
    expect(seriesApi.matchLibrary).toHaveBeenCalledWith(3);
  });

  it("opens auto-match from ?auto_match=1 and strips the query", async () => {
    const { router } = await mountPage("/libraries/3/review?state=unmatched&auto_match=1");
    expect(document.body.textContent).toContain("已锁定的不会被覆盖");
    expect(router.currentRoute.value.query.auto_match).toBeUndefined();
  });
});

describe("ReviewPage plan entry", () => {
  it("keeps plan generation in the review page and scopes it to the focused series", async () => {
    vi.mocked(seriesApi.getSeries).mockResolvedValue(high);
    const { wrapper, router } = await mountPage("/libraries/3/review?series=2");
    await wrapper.get("[data-testid='detail-generate-plan']").trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe("/libraries/3/review?series=2");
    expect(document.body.textContent).toContain("仅为选中的 1 部剧集生成计划");
  });
});

describe("ReviewPage cross-series candidate isolation", () => {
  it("does not carry candidates to a newly selected series", async () => {
    const { wrapper } = await mountPage("/libraries/3/review?series=2");
    vi.mocked(seriesApi.listCandidates).mockResolvedValue([candidate]);
    await wrapper.get("[data-testid='candidate-query'] input").setValue("Show");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    await flushPromises();
    expect(wrapper.findAll("[data-testid^='candidate-card-']")).toHaveLength(1);

    await wrapper.get("[data-testid='series-row-1']").trigger("click");
    await flushPromises();

    expect(wrapper.findAll("[data-testid^='candidate-card-']")).toHaveLength(0);
    pressKey("l");
    await flushPromises();
    expect(seriesApi.matchSeries).not.toHaveBeenCalled();
  });
});
