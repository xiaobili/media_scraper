import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { describe, expect, it } from "vitest";
import Drawer from "@/components/base/Drawer.vue";
import { i18n } from "@/i18n";

async function mountDrawer() {
  const wrapper = mount(Drawer, {
    props: {
      open: true,
      title: "编辑媒体源端点",
      description: "修改连接信息后保存。",
    },
    slots: { default: "<p>抽屉内容</p>" },
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
  await nextTick();
  return wrapper;
}

describe("Drawer", () => {
  it("renders a labelled dialog", async () => {
    const wrapper = await mountDrawer();
    const dialog = document.querySelector('[role="dialog"]');
    expect(dialog).not.toBeNull();
    expect(document.querySelector(".modal")).not.toBeNull();
    expect(document.querySelector(".modal-box")).not.toBeNull();
    expect(document.querySelector(".modal-box")?.className).toContain("shadow-none");
    expect(dialog?.textContent).toContain("编辑媒体源端点");
    expect(dialog?.textContent).toContain("抽屉内容");
    expect(dialog?.textContent).toContain("修改连接信息后保存。");
    expect(dialog?.getAttribute("aria-modal")).toBe("true");
    wrapper.unmount();
  });

  it("closes through the close button", async () => {
    const wrapper = await mountDrawer();
    const close = document.querySelector('[aria-label="关闭"]');
    expect(close).not.toBeNull();
    (close as HTMLElement).click();
    await nextTick();
    expect(wrapper.emitted("update:open")).toContainEqual([false]);
    wrapper.unmount();
  });

  it("closes on Escape", async () => {
    const wrapper = await mountDrawer();
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await nextTick();
    expect(wrapper.emitted("update:open")).toContainEqual([false]);
    wrapper.unmount();
  });

  it("closes when the backdrop is clicked", async () => {
    const wrapper = await mountDrawer();
    const modal = document.querySelector(".modal") as HTMLElement;
    modal.click();
    await nextTick();
    expect(wrapper.emitted("update:open")).toContainEqual([false]);
    wrapper.unmount();
  });

  it("stays open when the panel is clicked", async () => {
    const wrapper = await mountDrawer();
    const box = document.querySelector(".modal-box") as HTMLElement;
    box.click();
    await nextTick();
    const emissions = wrapper.emitted("update:open") ?? [];
    expect(emissions).not.toContainEqual([false]);
    wrapper.unmount();
  });

  it("applies the requested placement class", async () => {
    const wrapper = mount(Drawer, {
      props: { open: true, title: "候选", description: "候选列表", placement: "bottom" },
      slots: { default: "<p>内容</p>" },
      global: { plugins: [i18n] },
      attachTo: document.body,
    });
    await nextTick();
    expect(document.querySelector('[role="dialog"]')?.className).toContain("drawer--bottom");
    wrapper.unmount();
  });
});
