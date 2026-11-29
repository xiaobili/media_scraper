import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SecretField from "@/components/settings/SecretField.vue";
import { i18n } from "@/i18n";

describe("SecretField", () => {
  it("renders a daisyUI input for an unconfigured secret", () => {
    const wrapper = mount(SecretField, {
      props: { id: "tmdb-key", label: "API Key", configured: false, modelValue: null },
      global: { plugins: [i18n] },
    });

    expect(wrapper.find(".input").exists()).toBe(true);
  });

  it("renders daisyUI buttons for a configured secret", () => {
    const wrapper = mount(SecretField, {
      props: { id: "tmdb-key", label: "API Key", configured: true, modelValue: null },
      global: { plugins: [i18n] },
    });

    expect(wrapper.findAll(".btn").length).toBeGreaterThan(0);
  });
});
