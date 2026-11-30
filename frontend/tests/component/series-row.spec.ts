import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SeriesRow from "@/components/media/SeriesRow.vue";
import type { Series } from "@/domain/series";
import { i18n } from "@/i18n";

describe("SeriesRow selection", () => {
  it("marks the selected row with a daisyUI ring", () => {
    const wrapper = mount(SeriesRow, {
      props: { series, index: 1, selected: true },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get("[data-testid='series-row-7']").classes()).toContain("ring-1");
  });
});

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
  total_seasons: null,
  total_episodes: null,
  last_scraped_at_ms: null,
  seasons: [],
};

describe("SeriesRow", () => {
  it("renders the index, title, confidence and state", () => {
    const wrapper = mount(SeriesRow, {
      props: { series, index: 2, selected: false },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("02");
    expect(wrapper.text()).toContain("Show");
    expect(wrapper.text()).toContain("0.62");
    expect(wrapper.text()).toContain("低置信度");
    const row = wrapper.get("[data-testid='series-row-7']");
    expect(row.element.tagName).toBe("TR");
    expect(row.attributes("tabindex")).toBe("0");
  });

  it("selects the focused row with Enter or Space", async () => {
    const wrapper = mount(SeriesRow, {
      props: { series, index: 2, selected: false },
      global: { plugins: [i18n] },
    });
    const row = wrapper.get("[data-testid='series-row-7']");

    await row.trigger("keydown", { key: "Enter" });
    await row.trigger("keydown", { key: " " });

    expect(wrapper.emitted("select")).toEqual([[7], [7]]);
  });

  it("marks the selected row and emits select", async () => {
    const wrapper = mount(SeriesRow, {
      props: { series, index: 2, selected: true },
      global: { plugins: [i18n] },
    });
    const row = wrapper.get("[data-testid='series-row-7']");
    expect(row.attributes("tabindex")).toBe("0");
    expect(row.attributes("aria-current")).toBe("true");
    await row.trigger("click");
    expect(wrapper.emitted("select")).toEqual([[7]]);
  });

  it("falls back to a type block when the poster is missing", () => {
    const wrapper = mount(SeriesRow, {
      props: { series, index: 1, selected: false },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get("[data-testid='poster-fallback']").text()).toContain("电");
  });
});
