import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import AppButton from "@/components/base/AppButton.vue";

describe("AppButton", () => {
  it("renders daisyUI variants", () => {
    const primary = mount(AppButton, { props: { variant: "primary" } });
    expect(primary.classes()).toEqual(expect.arrayContaining(["btn", "btn-primary"]));

    const danger = mount(AppButton, { props: { variant: "danger" } });
    expect(danger.classes()).toContain("btn-error");

    const ghost = mount(AppButton, { props: { variant: "ghost" } });
    expect(ghost.classes()).toContain("btn-ghost");
  });

  it("shows a daisyUI spinner while loading", () => {
    const wrapper = mount(AppButton, { props: { loading: true } });
    expect(wrapper.find(".loading-spinner").exists()).toBe(true);
    expect(wrapper.attributes("aria-busy")).toBe("true");
  });
});
