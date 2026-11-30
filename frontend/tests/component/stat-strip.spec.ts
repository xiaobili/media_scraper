import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import StatStrip, { type StatItem } from "@/components/base/StatStrip.vue";

const items: StatItem[] = [
  { key: "review", label: "待审核", value: "18" },
  { key: "failed", label: "失败任务", value: "2", tone: "danger" },
];

describe("StatStrip", () => {
  it("renders every stat with its test id and value", () => {
    const wrapper = mount(StatStrip, { props: { items } });

    expect(wrapper.get('[data-testid="kpi-review"]').text()).toContain("18");
    expect(wrapper.get('[data-testid="kpi-review"]').text()).toContain("待审核");
    expect(wrapper.get('[data-testid="kpi-failed"]').text()).toContain("失败任务");
    expect(wrapper.get('[data-testid="kpi-failed"]').classes()).toContain("text-error");
  });

  it("supports a custom test id prefix", () => {
    const wrapper = mount(StatStrip, {
      props: { items, testIdPrefix: "review-kpi" },
    });

    expect(wrapper.get('[data-testid="review-kpi-review"]').text()).toContain("18");
    expect(wrapper.find('[data-testid="kpi-review"]').exists()).toBe(false);
  });
});
