import { mount, flushPromises } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import SeriesTable from "@/components/media/SeriesTable.vue";
import type { Series } from "@/domain/series";
import { i18n } from "@/i18n";
import type { LibrarySeriesFilters } from "@/lib/library-series-filters";

const series: Series = {
  id: 7,
  library_id: 3,
  folder_path: "/tv/Show",
  parsed_title: "Show",
  parsed_year: 2020,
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
  total_seasons: 5,
  total_episodes: 62,
  last_scraped_at_ms: Date.now() - 60_000,
  seasons: [],
};

const sparse: Series = {
  ...series,
  id: 8,
  parsed_title: "Second Show",
  provider: null,
  provider_subject_id: null,
  confidence: null,
  total_seasons: null,
  total_episodes: null,
};

const filters: LibrarySeriesFilters = {
  state: "all",
  q: "",
  page: 1,
  page_size: 50,
  series: null,
};

function mountTable(overrides: Record<string, unknown> = {}) {
  return mount(SeriesTable, {
    props: {
      series: [series],
      loading: false,
      error: null,
      filters,
      total: 1,
      ...overrides,
    },
    global: { plugins: [i18n] },
  });
}

afterEach(() => {
  vi.useRealTimers();
});

describe("SeriesTable", () => {
  it("renders the column headers and both rows", () => {
    const wrapper = mountTable({ series: [series, sparse], total: 2 });
    const headers = wrapper.findAll("th").map((header) => header.text());
    expect(headers).toEqual(
      expect.arrayContaining([
        "剧集",
        "匹配状态",
        "置信度",
        "元数据源",
        "季 / 集",
        "最后刮削",
        "操作",
      ]),
    );
    expect(wrapper.text()).toContain("Show");
    expect(wrapper.text()).toContain("2020");
    expect(wrapper.text()).toContain("5 / 62");
  });

  it("shows dashes for missing confidence, provider and counts", () => {
    const wrapper = mountTable({ series: [sparse], total: 1 });
    expect(wrapper.text()).toContain("—");
  });

  it("shows loading, error and empty states", () => {
    expect(mountTable({ loading: true }).text()).toContain("正在加载剧集");
    expect(mountTable({ error: new AppError(50002, "媒体源操作失败", 502) }).text()).toContain(
      "媒体源操作失败",
    );
    expect(mountTable({ series: [], total: 0 }).text()).toContain("还没有剧集");
  });

  it("emits select when a row is clicked and review without selecting", async () => {
    const wrapper = mountTable();
    await wrapper.get('[data-testid="series-table-row-7"]').trigger("click");
    expect(wrapper.emitted("select")).toContainEqual([7]);

    await wrapper.get('[data-testid="series-review-7"]').trigger("click");
    expect(wrapper.emitted("review")).toContainEqual([7]);
    expect(wrapper.emitted("select")).toHaveLength(1);
  });

  it("emits filter changes and resets the page", async () => {
    const wrapper = mountTable();
    await wrapper.get('[data-testid="series-state"]').setValue("locked");
    expect(wrapper.emitted("change")).toContainEqual([{ state: "locked", page: 1 }]);

    await wrapper.get('[data-testid="series-page-size"]').setValue("100");
    expect(wrapper.emitted("change")).toContainEqual([{ page_size: 100, page: 1 }]);
  });

  it("debounces the search query", async () => {
    vi.useFakeTimers();
    const wrapper = mountTable();
    await wrapper.get('[data-testid="series-search"] input').setValue("  Show  ");
    await vi.advanceTimersByTimeAsync(300);
    expect(wrapper.emitted("change")).toContainEqual([{ q: "Show", page: 1 }]);
  });

  it("pages through results", async () => {
    const wrapper = mountTable({ total: 120, filters: { ...filters, page: 1 } });
    expect(wrapper.text()).toContain("第 1 / 3 页");
    await wrapper.get('[data-testid="series-next"]').trigger("click");
    expect(wrapper.emitted("change")).toContainEqual([{ page: 2 }]);

    await wrapper.setProps({ filters: { ...filters, page: 3 } });
    expect(wrapper.get('[data-testid="series-next"]').attributes("disabled")).toBeDefined();
  });

  it("clears filters from the empty state", async () => {
    const wrapper = mountTable({
      series: [],
      total: 0,
      filters: { ...filters, state: "locked", q: "Show" },
    });
    await wrapper.get('[data-testid="series-clear-filters"]').trigger("click");
    expect(wrapper.emitted("change")).toContainEqual([{ state: "all", q: "", page: 1 }]);
    await flushPromises();
  });
});
