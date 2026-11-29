import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import AppPanel from "@/components/base/AppPanel.vue";

describe("AppPanel", () => {
  it("renders a 2px panel without shadows", () => {
    const wrapper = mount(AppPanel, {
      props: { title: "SERVICE MATRIX" },
      slots: {
        default: "<p>内容</p>",
        actions: "<button>操作</button>",
      },
    });

    expect(wrapper.classes()).toEqual(
      expect.arrayContaining(["rounded-xs", "border", "border-line"]),
    );
    expect(wrapper.classes()).not.toContain("shadow");
    expect(wrapper.text()).toContain("SERVICE MATRIX");
    expect(wrapper.text()).toContain("操作");
  });
});
