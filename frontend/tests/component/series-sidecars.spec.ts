import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SeriesSidecars from "@/components/plans/SeriesSidecars.vue";
import { planSeriesSidecarSchema } from "@/domain/plan";
import { i18n } from "@/i18n";

const sidecars = [
  planSeriesSidecarSchema.parse({
    id: 1,
    series_id: 7,
    series_title: "Show",
    folder_path: "/tv/Show",
    kind: "series_nfo",
    dst: "/tv/Show/tvshow.nfo",
    status: "succeeded",
  }),
  planSeriesSidecarSchema.parse({
    id: 2,
    series_id: 7,
    series_title: "Show",
    folder_path: "/tv/Show",
    kind: "poster",
    dst: "/tv/Show/poster.jpg",
    url: "u",
    status: "skipped",
  }),
  planSeriesSidecarSchema.parse({
    id: 3,
    series_id: 8,
    series_title: "Other",
    folder_path: "/tv/Other",
    kind: "season_poster",
    dst: "/tv/Other/season01-poster.jpg",
    url: "u",
    season: 1,
    status: "pending",
  }),
];

describe("SeriesSidecars", () => {
  it("groups files by series and shows statuses", () => {
    const wrapper = mount(SeriesSidecars, {
      props: { sidecars },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get('[data-testid="plan-series-sidecars"]').text()).toContain(
      "剧集级产物",
    );
    expect(wrapper.findAll('[data-testid="plan-series-group"]')).toHaveLength(2);
    expect(wrapper.text()).toContain("Show");
    expect(wrapper.text()).toContain("/tv/Show");
    expect(wrapper.text()).toContain("tvshow.nfo");
    expect(wrapper.text()).toContain("poster.jpg");
    expect(wrapper.text()).toContain("season01-poster.jpg");
    expect(wrapper.text()).toContain("已跳过");
  });

  it("renders nothing when there are no series sidecars", () => {
    const wrapper = mount(SeriesSidecars, {
      props: { sidecars: [] },
      global: { plugins: [i18n] },
    });
    expect(wrapper.find('[data-testid="plan-series-sidecars"]').exists()).toBe(false);
  });
});
