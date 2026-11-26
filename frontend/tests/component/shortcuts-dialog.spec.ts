import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, it } from "vitest";
import ShortcutsDialog from "@/components/shell/ShortcutsDialog.vue";
import { i18n } from "@/i18n";

afterEach(() => {
  document.body.innerHTML = "";
});

function dialogEl(): HTMLElement {
  const dialog = document.querySelector<HTMLElement>("[data-testid='shortcuts-dialog']");
  if (!dialog) throw new Error("shortcuts dialog missing");
  return dialog;
}

describe("ShortcutsDialog", () => {
  it("lists the global and review shortcuts", async () => {
    mount(ShortcutsDialog, {
      props: { open: true },
      global: { plugins: [i18n] },
      attachTo: document.body,
    });
    await flushPromises();

    expect(dialogEl().textContent).toContain("⌘K / Ctrl+K");
    expect(dialogEl().textContent).toContain("打开命令面板");
    expect(dialogEl().textContent).toContain("审核");
    expect(dialogEl().textContent).toContain("关闭抽屉 / 弹窗 / 命令面板");
  });

  it("closes on Escape", async () => {
    const wrapper = mount(ShortcutsDialog, {
      props: { open: true },
      global: { plugins: [i18n] },
      attachTo: document.body,
    });
    await flushPromises();
    dialogEl().dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    expect(wrapper.emitted("update:open")).toContainEqual([false]);
  });
});
