import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import Banner from "@/components/base/Banner.vue";

describe("Banner", () => {
  it("renders a daisyUI alert with the tone role", () => {
    const warning = mount(Banner, {
      props: { tone: "warning" },
      slots: { default: "注意" },
    });
    expect(warning.classes()).toEqual(expect.arrayContaining(["alert", "alert-warning"]));
    expect(warning.attributes("role")).toBe("alert");

    const info = mount(Banner, {
      props: { tone: "info" },
      slots: { default: "提示" },
    });
    expect(info.classes()).toContain("alert-info");
    expect(info.attributes("role")).toBe("status");
  });
});
