import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import ConfirmArm from "@/components/plans/ConfirmArm.vue";
import { i18n } from "@/i18n";

describe("ConfirmArm", () => {
  it("requires the checkbox before confirming", async () => {
    const wrapper = mount(ConfirmArm, {
      props: { count: 128 },
      global: { plugins: [i18n] },
    });
    expect(wrapper.text()).toContain("确认只表示你同意这份变更清单");
    expect(wrapper.get('[data-testid="confirm-arm-submit"]').attributes("disabled")).toBeDefined();
    await wrapper.get('[data-testid="confirm-arm-checkbox"]').setValue(true);
    await wrapper.get('[data-testid="confirm-arm-submit"]').trigger("click");
    expect(wrapper.emitted("confirm")).toHaveLength(1);
  });

  it("disables submit while busy", () => {
    const wrapper = mount(ConfirmArm, {
      props: { count: 2, busy: true },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get('[data-testid="confirm-arm-submit"]').attributes("disabled")).toBeDefined();
  });

  it("emits cancel", async () => {
    const wrapper = mount(ConfirmArm, {
      props: { count: 2 },
      global: { plugins: [i18n] },
    });
    await wrapper.get('[data-testid="confirm-arm-cancel"]').trigger("click");
    expect(wrapper.emitted("cancel")).toHaveLength(1);
  });
});
