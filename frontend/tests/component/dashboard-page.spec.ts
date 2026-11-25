import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";
import DashboardPage from "@/pages/DashboardPage.vue";

describe("DashboardPage", () => {
  it("renders the stage 0 notice", () => {
    const wrapper = mount(DashboardPage, { global: { plugins: [i18n] } });
    expect(wrapper.text()).toContain("仪表盘");
    expect(wrapper.text()).toContain("阶段 0");
  });
});
