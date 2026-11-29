import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { AppError } from "@/api/normalize";
import CandidatePanel from "@/components/media/CandidatePanel.vue";
import type { Candidate, Series } from "@/domain/series";
import { i18n } from "@/i18n";

const series: Series = {
  id: 7,
  library_id: 3,
  folder_path: "/tv/Show",
  parsed_title: "Show",
  parsed_year: 2020,
  media_type: "tv",
  provider: "tmdb",
  provider_subject_id: "100",
  match_state: "matched",
  confidence: 0.9,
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
};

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

function mountPanel(overrides: Record<string, unknown> = {}) {
  return mount(CandidatePanel, {
    props: {
      series,
      candidates: [],
      loading: false,
      error: null,
      searched: false,
      searchedQuery: "",
      searchedProvider: null,
      busySubjectId: null,
      ...overrides,
    },
    global: { plugins: [i18n] },
  });
}

describe("CandidatePanel", () => {
  it("does not search on mount and searches with the trimmed draft", async () => {
    const wrapper = mountPanel();
    expect(wrapper.text()).toContain("不会自动请求");
    await wrapper.get("[data-testid='candidate-query'] input").setValue("  Show  ");
    await wrapper.get("[data-testid='candidate-search']").trigger("click");
    expect(wrapper.emitted("search")).toEqual([[{ query: "Show", provider: null }]]);
  });

  it("renders candidates and emits lock actions", async () => {
    const wrapper = mountPanel({ candidates: [candidate], searched: true, searchedQuery: "Show" });
    expect(wrapper.text()).toContain("0.94");
    await wrapper.get("[data-testid='candidate-lock-100']").trigger("click");
    expect(wrapper.emitted("lock")?.[0]?.[0]).toMatchObject({ subject_id: "100" });
  });

  it("keeps candidates when an error is present", () => {
    const wrapper = mountPanel({
      candidates: [candidate],
      searched: true,
      error: new AppError(42901, "请求过于频繁", 429),
    });
    expect(wrapper.findAll("[data-testid^='candidate-card-']")).toHaveLength(1);
    expect(wrapper.get("[data-testid='candidate-card-100']").classes()).toContain("card");
    expect(wrapper.text()).toContain("42901");
    expect(wrapper.text()).toContain("已保留上次的候选");
  });

  it("validates the manual id and emits the lock request", async () => {
    const wrapper = mountPanel();
    await wrapper.get("[data-testid='candidate-manual-toggle']").trigger("click");
    await wrapper.get("[data-testid='candidate-manual-submit']").trigger("click");
    expect(wrapper.text()).toContain("请输入 TMDB / Bangumi ID");
    expect(wrapper.emitted("manualLock")).toBeUndefined();

    await wrapper.get("[data-testid='candidate-manual-id'] input").setValue(" 100 ");
    await wrapper.get("[data-testid='candidate-manual-submit']").trigger("click");
    expect(wrapper.emitted("manualLock")).toEqual([[{ provider: "tmdb", subjectId: "100" }]]);
    await flushPromises();
  });
});
