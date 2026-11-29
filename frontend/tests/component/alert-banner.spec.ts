import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import AlertBanner from "@/components/base/AlertBanner.vue";

describe("AlertBanner", () => {
  it("renders a daisyUI alert with title and actions", () => {
    const wrapper = mount(AlertBanner, {
      props: { tone: "danger", title: "任务失败" },
      slots: {
        default: "2 个任务失败",
        actions: "<button>查看</button>",
      },
    });

    expect(wrapper.classes()).toEqual(expect.arrayContaining(["alert", "alert-error"]));
    expect(wrapper.attributes("role")).toBe("alert");
    expect(wrapper.text()).toContain("任务失败");
    expect(wrapper.text()).toContain("2 个任务失败");
    expect(wrapper.text()).toContain("查看");
  });
});
