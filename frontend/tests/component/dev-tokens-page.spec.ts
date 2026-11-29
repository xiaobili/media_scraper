import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";
import DevTokensPage from "@/pages/DevTokensPage.vue";

describe("DevTokensPage", () => {
  it("renders the palette, type scale, spacing and component states", () => {
    const wrapper = mount(DevTokensPage, { global: { plugins: [i18n] } });
    expect(wrapper.text()).toContain("设计 token");
    expect(wrapper.text()).toContain("色板");
    expect(wrapper.text()).toContain("字体与排版");
    expect(wrapper.text()).toContain("间距与圆角");
    expect(wrapper.text()).toContain("组件状态");
    expect(wrapper.get('[data-testid="tokens-primary"]')).toBeTruthy();
    expect(wrapper.get('[data-testid="tokens-danger"]')).toBeTruthy();
    expect(wrapper.find('[data-theme="ms-dark"]').exists()).toBe(true);
    expect(wrapper.find('[data-theme="ms-light"]').exists()).toBe(true);
  });
});
