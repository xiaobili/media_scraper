import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SeasonBlock from "@/components/media/SeasonBlock.vue";
import type { Season } from "@/domain/series";
import { i18n } from "@/i18n";

const season: Season = {
  id: 1,
  season_number: 1,
  name: "Season 1",
  overview: null,
  air_date: null,
  poster_url: null,
  episode_count: 2,
  episodes: [
    {
      id: 1,
      season_id: 1,
      episode_number: 1,
      title: "Pilot",
      overview: null,
      air_date: "2020-01-01",
      runtime_minutes: 45,
      still_url: null,
      rating: null,
    },
    {
      id: 2,
      season_id: 1,
      episode_number: 2,
      title: null,
      overview: null,
      air_date: null,
      runtime_minutes: null,
      still_url: null,
      rating: null,
    },
  ],
};

describe("SeasonBlock", () => {
  it("expands and collapses with aria-expanded", async () => {
    const wrapper = mount(SeasonBlock, {
      props: { season, defaultOpen: false },
      global: { plugins: [i18n] },
    });
    const button = wrapper.get("button");
    expect(button.attributes("aria-expanded")).toBe("false");
    await button.trigger("click");
    expect(button.attributes("aria-expanded")).toBe("true");
    expect(wrapper.text()).toContain("S01E01");
    expect(wrapper.text()).toContain("Pilot");
    expect(wrapper.text()).toContain("—");
  });
});
