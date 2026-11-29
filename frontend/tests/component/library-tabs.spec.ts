import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it } from "vitest";
import LibraryTabs from "@/components/libraries/LibraryTabs.vue";
import { i18n } from "@/i18n";

afterEach(() => {
  document.body.innerHTML = "";
});

describe("LibraryTabs", () => {
  it("renders six tabs and emits the clicked tab", async () => {
    const wrapper = mount(LibraryTabs, {
      props: { modelValue: "overview" },
      global: { plugins: [i18n] },
    });

    const tabs = wrapper.findAll('[role="tab"]');
    expect(tabs).toHaveLength(6);
    expect(wrapper.get('[role="tablist"]').classes()).toContain("tabs");
    expect(tabs[0]!.attributes("aria-selected")).toBe("true");

    await tabs[2]!.trigger("click");
    expect(wrapper.emitted("update:modelValue")).toContainEqual(["exclusions"]);
  });

  it("moves focus and emits on arrow keys", async () => {
    const wrapper = mount(LibraryTabs, {
      props: { modelValue: "overview" },
      global: { plugins: [i18n] },
      attachTo: document.body,
    });

    await wrapper.get('[data-testid="library-tab-overview"]').trigger("keydown", {
      key: "ArrowRight",
    });
    expect(wrapper.emitted("update:modelValue")).toContainEqual(["series"]);
    expect(document.activeElement).toBe(wrapper.get('[data-testid="library-tab-series"]').element);
  });
});
