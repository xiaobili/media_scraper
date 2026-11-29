import { mount } from "@vue/test-utils";
import { createPinia } from "pinia";
import { describe, expect, it } from "vitest";
import AppearanceSettings from "@/components/settings/AppearanceSettings.vue";
import { i18n } from "@/i18n";

describe("AppearanceSettings", () => {
  it("renders the theme and density controls as daisyUI joins", () => {
    const wrapper = mount(AppearanceSettings, {
      global: { plugins: [createPinia(), i18n] },
    });

    expect(wrapper.findAll(".join").length).toBeGreaterThanOrEqual(2);
  });
});
