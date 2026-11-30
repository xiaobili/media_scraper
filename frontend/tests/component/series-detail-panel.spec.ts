import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SeriesDetailPanel from "@/components/media/SeriesDetailPanel.vue";
import type { Series } from "@/domain/series";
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
  confidence: 0.82,
  locked: false,
  title: "剧名",
  original_title: "Original",
  overview: "简介",
  premiered_date: "2020-01-01",
  status: "Ended",
  rating: 8.2,
  votes: 10,
  genres: ["剧情"],
  studios: ["Studio"],
  external_ids: {},
  poster_url: null,
  fanart_url: null,
  total_seasons: 1,
  total_episodes: 1,
  last_scraped_at_ms: null,
  seasons: [
    {
      id: 1,
      season_number: 1,
      name: "Season 1",
      overview: null,
      air_date: null,
      poster_url: null,
      episode_count: 1,
      episodes: [
        {
          id: 1,
          season_id: 1,
          episode_number: 1,
          title: "Pilot",
          overview: null,
          air_date: null,
          runtime_minutes: null,
          still_url: null,
          rating: null,
        },
      ],
    },
  ],
};

describe("SeriesDetailPanel candidates slot", () => {
  it("renders the candidates slot before the season/file tabs", () => {
    const wrapper = mount(SeriesDetailPanel, {
      props: { series, files: [], filesLoading: false, filesError: null },
      slots: { candidates: '<div data-testid="candidates-slot" />' },
      global: { plugins: [i18n] },
    });

    const slot = wrapper.get('[data-testid="candidates-slot"]');
    const tabs = wrapper.get('[data-testid="detail-tab-seasons"]');
    expect(
      slot.element.compareDocumentPosition(tabs.element) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("hides the candidates action when candidates are inline", () => {
    const wrapper = mountPanel({ showCandidatesAction: false });
    expect(wrapper.find('[data-testid="detail-candidates"]').exists()).toBe(false);
  });
});

function mountPanel(overrides: Record<string, unknown> = {}) {
  return mount(SeriesDetailPanel, {
    props: {
      series,
      files: [],
      filesLoading: false,
      filesError: null,
      ...overrides,
    },
    global: { plugins: [i18n] },
  });
}

describe("SeriesDetailPanel", () => {
  it("shows parsed and matched rows and the locked state", () => {
    const wrapper = mountPanel({ series: { ...series, match_state: "locked", locked: true } });
    expect(wrapper.text()).toContain("解析");
    expect(wrapper.text()).toContain("匹配");
    expect(wrapper.text()).toContain("TMDB");
    expect(wrapper.text()).toContain("100");
    expect(wrapper.text()).toContain("0.82");
    expect(wrapper.text()).toContain("已锁定");
  });

  it("switches to files and shows real rows", () => {
    const wrapper = mountPanel({
      files: [
        {
          id: 4,
          series_id: 7,
          library_id: 3,
          endpoint_id: 1,
          path: "/tv/Show/Show.S01E01.mkv",
          parent_path: "/tv/Show",
          name: "Show.S01E01.mkv",
          ext: "mkv",
          size_bytes: 10,
          mtime_ms: 1,
          season_number: 1,
          episode_start: 1,
          episode_end: null,
          episode_title_hint: null,
          quality: null,
          source_tag: null,
          video_codec: null,
          audio_codec: null,
          release_group: null,
          subtitle_language: null,
          version: null,
          parse_state: "parsed",
          parse_confidence: null,
          index_state: "active",
        },
      ],
    });
    return wrapper
      .get("[data-testid='detail-tab-files']")
      .trigger("click")
      .then(() => {
        expect(wrapper.text()).toContain("Show.S01E01.mkv");
      });
  });

  it("emits scrape, clear, ignore, candidates and generatePlan", async () => {
    const wrapper = mountPanel();
    await wrapper.get("[data-testid='detail-scrape']").trigger("click");
    await wrapper.get("[data-testid='detail-candidates']").trigger("click");
    await wrapper.get("[data-testid='detail-clear']").trigger("click");
    await wrapper.get("[data-testid='detail-ignore']").trigger("click");
    await wrapper.get("[data-testid='detail-generate-plan']").trigger("click");
    expect(wrapper.emitted("scrape")).toHaveLength(1);
    expect(wrapper.emitted("openCandidates")).toHaveLength(1);
    expect(wrapper.emitted("clearMatch")).toHaveLength(1);
    expect(wrapper.emitted("ignore")).toHaveLength(1);
    expect(wrapper.emitted("generatePlan")).toHaveLength(1);
  });

  it("disables ignore for locked series and scrape without a match", () => {
    const locked = mountPanel({ series: { ...series, match_state: "locked", locked: true } });
    expect(locked.get("[data-testid='detail-ignore']").attributes("disabled")).toBeDefined();
    const unmatched = mountPanel({
      series: {
        ...series,
        provider: null,
        provider_subject_id: null,
        match_state: "unmatched",
      },
    });
    expect(unmatched.get("[data-testid='detail-scrape']").attributes("disabled")).toBeDefined();
    expect(
      unmatched.get("[data-testid='detail-generate-plan']").attributes("disabled"),
    ).toBeDefined();
  });

  it("shows the unignore action for an ignored series", async () => {
    const wrapper = mountPanel({ series: { ...series, match_state: "ignored" } });
    await wrapper.get("[data-testid='detail-unignore']").trigger("click");
    expect(wrapper.emitted("unignore")).toHaveLength(1);
  });
});
