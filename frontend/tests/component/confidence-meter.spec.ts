import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import ConfidenceMeter from "@/components/media/ConfidenceMeter.vue";
import { i18n } from "@/i18n";

function mountMeter(confidence: number | null, locked = false) {
  return mount(ConfidenceMeter, {
    props: { confidence, locked },
    global: { plugins: [i18n] },
  });
}

describe("ConfidenceMeter", () => {
  it("uses success, warning and danger thresholds", () => {
    expect(mountMeter(0.9).get("[data-tone]").attributes("data-tone")).toBe("success");
    expect(mountMeter(0.7).get("[data-tone]").attributes("data-tone")).toBe("warning");
    expect(mountMeter(0.4).get("[data-tone]").attributes("data-tone")).toBe("danger");
    expect(mountMeter(null).get("[data-tone]").attributes("data-tone")).toBe("muted");
  });

  it("shows the numeric value, textual label and lock", () => {
    const wrapper = mountMeter(0.82, true);
    expect(wrapper.text()).toContain("0.82");
    expect(wrapper.text()).toContain("中");
    expect(wrapper.find("[data-testid='confidence-lock']").exists()).toBe(true);
  });
});
