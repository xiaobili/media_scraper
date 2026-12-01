import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import ReviewSelectionStrip from "@/components/media/ReviewSelectionStrip.vue";
import { i18n } from "@/i18n";

describe("ReviewSelectionStrip", () => {
  it("shows shared and plan-eligible counts and exposes both actions", async () => {
    const wrapper = mount(ReviewSelectionStrip, {
      props: {
        items: [],
        selectedCount: 2,
        planEligibleCount: 1,
        running: false,
        batchDisabled: false,
      },
      global: { plugins: [i18n] },
    });

    expect(wrapper.text()).toContain("已选 2 部剧集");
    expect(wrapper.text()).toContain("计划包含 1 部");
    await wrapper.get("[data-testid='selection-generate-plan']").trigger("click");
    await wrapper.get("[data-testid='batch-start']").trigger("click");
    await wrapper.get("[data-testid='selection-clear']").trigger("click");

    expect(wrapper.emitted("generatePlan")).toHaveLength(1);
    expect(wrapper.emitted("start")).toHaveLength(1);
    expect(wrapper.emitted("clear")).toHaveLength(1);
  });

  it("keeps plan generation enabled above 20 while explaining and disabling batch", async () => {
    const wrapper = mount(ReviewSelectionStrip, {
      props: {
        items: [],
        selectedCount: 21,
        planEligibleCount: 2,
        running: false,
        batchDisabled: true,
      },
      global: { plugins: [i18n] },
    });

    expect(wrapper.get("[data-testid='batch-start']").attributes("disabled")).toBeDefined();
    expect(
      wrapper.get("[data-testid='selection-generate-plan']").attributes("disabled"),
    ).toBeUndefined();
    expect(wrapper.text()).toContain("锁定并刮削最多支持 20 部剧集");
  });

  it("disables plan generation if no selected series is eligible", () => {
    const wrapper = mount(ReviewSelectionStrip, {
      props: {
        items: [],
        selectedCount: 1,
        planEligibleCount: 0,
        running: false,
        batchDisabled: false,
      },
      global: { plugins: [i18n] },
    });

    expect(
      wrapper.get("[data-testid='selection-generate-plan']").attributes("disabled"),
    ).toBeDefined();
  });

  it("emits generateStrmPlan when the strm button is clicked", async () => {
    const wrapper = mount(ReviewSelectionStrip, {
      props: {
        items: [],
        selectedCount: 2,
        planEligibleCount: 1,
        running: false,
        batchDisabled: false,
      },
      global: { plugins: [i18n] },
    });

    expect(wrapper.text()).toContain("为符合条件的剧集生成STRM计划");
    await wrapper.get("[data-testid='selection-generate-strm-plan']").trigger("click");
    expect(wrapper.emitted("generateStrmPlan")).toHaveLength(1);
  });

  it("disables strm plan when disabled and shows the reason", () => {
    const wrapper = mount(ReviewSelectionStrip, {
      props: {
        items: [],
        selectedCount: 1,
        planEligibleCount: 1,
        running: false,
        batchDisabled: false,
        strmPlanDisabled: true,
        strmPlanTitle: "请先配置 STRM 镜像",
      },
      global: { plugins: [i18n] },
    });

    const button = wrapper.get("[data-testid='selection-generate-strm-plan']");
    expect(button.attributes("disabled")).toBeDefined();
    expect(button.attributes("title")).toBe("请先配置 STRM 镜像");
  });

  it("disables strm plan when no selected series is eligible", () => {
    const wrapper = mount(ReviewSelectionStrip, {
      props: {
        items: [],
        selectedCount: 1,
        planEligibleCount: 0,
        running: false,
        batchDisabled: false,
      },
      global: { plugins: [i18n] },
    });

    expect(
      wrapper.get("[data-testid='selection-generate-strm-plan']").attributes("disabled"),
    ).toBeDefined();
  });

  it("renders per-item statuses and stop", async () => {
    const wrapper = mount(ReviewSelectionStrip, {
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
        planEligibleCount: 2,
        running: true,
        batchDisabled: true,
      },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("完成");
    expect(wrapper.text()).toContain("失败");
    await wrapper.get("[data-testid='batch-stop']").trigger("click");
    expect(wrapper.emitted("stop")).toHaveLength(1);
  });
});
