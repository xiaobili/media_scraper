import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import ReviewBatchStrip from "@/components/media/ReviewBatchStrip.vue";
import { i18n } from "@/i18n";

describe("ReviewBatchStrip", () => {
  it("shows the selected count, action and stop state", async () => {
    const wrapper = mount(ReviewBatchStrip, {
      props: {
        items: [],
        selectedCount: 3,
        running: false,
      },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("已选 3 / 20");
    await wrapper.get("[data-testid='batch-start']").trigger("click");
    expect(wrapper.emitted("start")).toHaveLength(1);
  });

  it("renders per-item statuses and stop", async () => {
    const wrapper = mount(ReviewBatchStrip, {
      props: {
        items: [
          { seriesId: 1, title: "A", status: "done", locked: true, error: null, skipReason: null },
          {
            seriesId: 2,
            title: "B",
            status: "failed",
            locked: true,
            error: null,
            skipReason: null,
          },
        ],
        selectedCount: 2,
        running: true,
      },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("完成");
    expect(wrapper.text()).toContain("失败");
    await wrapper.get("[data-testid='batch-stop']").trigger("click");
    expect(wrapper.emitted("stop")).toHaveLength(1);
  });
});
