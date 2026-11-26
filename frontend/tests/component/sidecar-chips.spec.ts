import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SidecarChips from "@/components/plans/SidecarChips.vue";
import { planSidecarsSchema } from "@/domain/plan";
import { i18n } from "@/i18n";

const sidecars = planSidecarsSchema.parse({
  episode_nfo: { dst: "/tv/Show/Season 01/Show.S01E01.nfo" },
  series_nfo: { dst: "/tv/Show/tvshow.nfo" },
  images: [{ kind: "poster", url: "u", dst: "/tv/Show/poster.jpg" }],
});

describe("SidecarChips", () => {
  it("renders one chip per sidecar and falls back to a dash", () => {
    const wrapper = mount(SidecarChips, {
      props: { sidecars },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("Show.S01E01.nfo");
    expect(wrapper.text()).toContain("tvshow.nfo");
    expect(wrapper.text()).toContain("poster.jpg");
    expect(wrapper.findAll('[data-testid="plan-sidecar"]')).toHaveLength(3);
  });

  it("renders a dash when no sidecars exist", () => {
    const wrapper = mount(SidecarChips, {
      props: { sidecars: { episode_nfo: null, series_nfo: null, images: [] } },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("—");
  });

  it("shows unknown sidecar fields as a JSON summary instead of crashing", () => {
    const wrapper = mount(SidecarChips, {
      props: { sidecars: planSidecarsSchema.parse({ unexpected: { shape: true } }) },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("未知产物");
    expect(wrapper.text()).toContain("unexpected");
  });
});
