import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import ReviewPlanStrip from "@/components/media/ReviewPlanStrip.vue";
import { i18n } from "@/i18n";

describe("ReviewPlanStrip", () => {
  it("shows the selected count and emits generate and clear actions", async () => {
    const wrapper = mount(ReviewPlanStrip, {
      props: { selectedCount: 2 },
      global: { plugins: [i18n] },
    });

    expect(wrapper.text()).toContain("已选 2 部剧集用于生成计划");
    await wrapper.get("[data-testid='review-plan-generate']").trigger("click");
    await wrapper.get("[data-testid='review-plan-clear']").trigger("click");

    expect(wrapper.emitted("generate")).toHaveLength(1);
    expect(wrapper.emitted("clear")).toHaveLength(1);
  });
});
