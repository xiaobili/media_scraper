import { mount } from "@vue/test-utils";
import { h } from "vue";
import { describe, expect, it } from "vitest";
import Field from "@/components/base/Field.vue";
import AppInput from "@/components/base/AppInput.vue";
import { i18n } from "@/i18n";

describe("Field", () => {
  it("renders the daisyUI fieldset shell", () => {
    const wrapper = mount(Field, {
      props: { label: "用户名" },
      slots: { default: () => h("input") },
    });
    expect(wrapper.find(".fieldset").exists()).toBe(true);
  });

  it("associates the label, hint and error with the input", () => {
    const wrapper = mount(Field, {
      props: { label: "用户名", hint: "登录名", error: "请输入用户名", required: true },
      slots: {
        default: (slotProps: { id: string; describedBy: string; invalid: boolean }) =>
          h("input", {
            id: slotProps.id,
            "aria-describedby": slotProps.describedBy,
            "aria-invalid": slotProps.invalid,
          }),
      },
    });

    const label = wrapper.get("label");
    const input = wrapper.get("input");
    const describedBy = input.attributes("aria-describedby")!.split(" ");
    expect(label.attributes("for")).toBe(input.attributes("id"));
    expect(describedBy).toHaveLength(2);
    expect(wrapper.text()).toContain("登录名");
    expect(wrapper.text()).toContain("请输入用户名");
    expect(input.attributes("aria-invalid")).toBe("true");
    expect(label.text()).toContain("用户名");
  });
});

describe("AppInput", () => {
  it("toggles password visibility and announces the action", async () => {
    const wrapper = mount(AppInput, {
      props: { modelValue: "secret", type: "password", id: "password" },
      global: { plugins: [i18n] },
    });

    expect(wrapper.get("input").attributes("type")).toBe("password");
    expect(wrapper.get('button[type="button"]').attributes("aria-label")).toBe("显示密码");

    await wrapper.get('button[type="button"]').trigger("click");
    expect(wrapper.get("input").attributes("type")).toBe("text");
    expect(wrapper.get('button[type="button"]').attributes("aria-label")).toBe("隐藏密码");
  });
});
