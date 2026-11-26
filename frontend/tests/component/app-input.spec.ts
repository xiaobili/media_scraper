import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { describe, expect, it } from "vitest";
import AppInput from "@/components/base/AppInput.vue";
import { i18n } from "@/i18n";

describe("AppInput focus", () => {
  it("exposes focus and focuses the native input", async () => {
    const wrapper = mount(AppInput, {
      props: { modelValue: "" },
      global: { plugins: [i18n] },
      attachTo: document.body,
    });
    (wrapper.vm as unknown as { focus: () => void }).focus();
    await nextTick();
    expect(document.activeElement).toBe(wrapper.get("input").element);
    wrapper.unmount();
  });
});
