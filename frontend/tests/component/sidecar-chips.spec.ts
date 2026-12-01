import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SidecarChips from "@/components/plans/SidecarChips.vue";
import { planSidecarsSchema } from "@/domain/plan";
import { i18n } from "@/i18n";

const sidecars = planSidecarsSchema.parse({
  episode_nfo: { dst: "/tv/Show/Season 01/Show.S01E01.nfo" },
  images: [{ kind: "thumb", url: "u", dst: "/tv/Show/Season 01/Show.S01E01-thumb.jpg" }],
});

describe("SidecarChips", () => {
  it("renders one chip per sidecar and falls back to a dash", () => {
    const wrapper = mount(SidecarChips, {
      props: { sidecars },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("Show.S01E01.nfo");
    expect(wrapper.text()).toContain("Show.S01E01-thumb.jpg");
    expect(wrapper.findAll('[data-testid="plan-sidecar"]')).toHaveLength(2);
  });

  it("renders a dash when no sidecars exist", () => {
    const wrapper = mount(SidecarChips, {
      props: { sidecars: { episode_nfo: null, images: [] } },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("—");
  });

  it("renders strm change types and conflict reasons", () => {
    const wrapper = mount(SidecarChips, {
      props: {
        sidecars: planSidecarsSchema.parse({
          strm: {
            url: "http://nas/d/a",
            changes: [
              { kind: "strm", change: "create", dst: "/mirror/a.strm" },
              { kind: "poster", change: "delete", dst: "/mirror/a.jpg" },
              {
                kind: "strm",
                change: "conflict",
                dst: "/mirror/b.strm",
                reason: "文件已被外部修改",
              },
            ],
          },
        }),
      },
      global: { plugins: [i18n] },
    });

    expect(wrapper.find('[data-testid="plan-strm"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("新建 a.strm");
    expect(wrapper.text()).toContain("删除 a.jpg");
    expect(wrapper.text()).toContain("文件已被外部修改");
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
