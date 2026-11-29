import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import { i18n } from "@/i18n";

describe("EmptyState", () => {
  it("renders the message and the action slot", () => {
    const wrapper = mount(EmptyState, {
      props: { title: "还没有媒体库", description: "先添加一个媒体源端点。" },
      slots: { default: "<button>去添加</button>" },
    });

    expect(wrapper.text()).toContain("还没有媒体库");
    expect(wrapper.text()).toContain("先添加一个媒体源端点。");
    expect(wrapper.get("button").text()).toBe("去添加");
    expect(wrapper.get(".empty-state").classes()).toContain("border");
  });
});

describe("ErrorState", () => {
  it("shows the business code and emits retry", async () => {
    const wrapper = mount(ErrorState, {
      props: {
        code: 50002,
        title: "无法读取媒体源端点",
        message: "OpenList 请求失败。",
        retryable: true,
      },
      global: { plugins: [i18n] },
    });

    expect(wrapper.text()).toContain("50002");
    expect(wrapper.text()).toContain("OpenList 请求失败。");
    expect(wrapper.get(".error-state").classes()).toContain("border-error");
    await wrapper.get("button").trigger("click");
    expect(wrapper.emitted("retry")).toHaveLength(1);
  });
});
