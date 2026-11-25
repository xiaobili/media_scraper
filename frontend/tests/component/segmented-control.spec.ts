import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SegmentedControl from "@/components/base/SegmentedControl.vue";

const options = [
  { value: "tv", label: "电视剧" },
  { value: "anime", label: "动漫" },
  { value: "movie", label: "电影" },
];

describe("SegmentedControl", () => {
  it("renders radios and emits the selected value", async () => {
    const wrapper = mount(SegmentedControl, {
      props: { modelValue: "tv", options, name: "media-type", label: "媒体类型" },
    });

    const radios = wrapper.findAll('input[type="radio"]');
    expect(radios).toHaveLength(3);
    expect((radios[0]!.element as HTMLInputElement).checked).toBe(true);
    expect((radios[1]!.element as HTMLInputElement).checked).toBe(false);

    await radios[1]!.setValue();
    expect(wrapper.emitted("update:modelValue")).toContainEqual(["anime"]);
  });

  it("disables every radio when disabled", () => {
    const wrapper = mount(SegmentedControl, {
      props: { modelValue: "tv", options, name: "media-type", disabled: true },
    });

    for (const radio of wrapper.findAll('input[type="radio"]')) {
      expect(radio.attributes("disabled")).toBeDefined();
    }
  });
});
