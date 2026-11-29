import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { describe, expect, it } from "vitest";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import { i18n } from "@/i18n";

async function mountDialog(extra: Record<string, unknown> = {}) {
  const wrapper = mount(ConfirmDialog, {
    props: {
      open: true,
      title: "删除媒体库",
      description: "将删除索引与配置；媒体文件不会被删除。",
      confirmLabel: "删除",
      cancelLabel: "取消",
      danger: true,
      requireText: "剧集库",
      ...extra,
    },
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
  await nextTick();
  return wrapper;
}

function buttons(): HTMLButtonElement[] {
  return Array.from(document.querySelectorAll('[role="alertdialog"] button'));
}

function confirmButton(): HTMLButtonElement {
  const button = buttons().find((item) => item.textContent?.includes("删除"));
  if (!button) throw new Error("confirm button missing");
  return button;
}

async function typeConfirmation(value: string): Promise<void> {
  const input = document.querySelector<HTMLInputElement>('[role="alertdialog"] input');
  if (!input) throw new Error("confirmation input missing");
  input.value = value;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await nextTick();
}

describe("ConfirmDialog", () => {
  it("requires the exact confirmation text", async () => {
    const wrapper = await mountDialog();
    expect(document.querySelector(".modal")).not.toBeNull();
    expect(document.querySelector(".modal-box")).not.toBeNull();
    expect(document.querySelector(".modal-box")?.className).toContain("shadow-none");
    expect(confirmButton().disabled).toBe(true);

    await typeConfirmation("剧集");
    expect(confirmButton().disabled).toBe(true);

    await typeConfirmation("剧集库");
    expect(confirmButton().disabled).toBe(false);
    wrapper.unmount();
  });

  it("keeps confirm disabled when confirmDisabled is set", async () => {
    const wrapper = await mountDialog({ confirmDisabled: true });
    await typeConfirmation("剧集库");
    expect(confirmButton().disabled).toBe(true);
    wrapper.unmount();
  });

  it("emits confirm and cancel", async () => {
    const wrapper = await mountDialog();
    await typeConfirmation("剧集库");
    confirmButton().click();
    await nextTick();
    expect(wrapper.emitted("confirm")).toHaveLength(1);
    const cancel = buttons().find((item) => item.textContent?.includes("取消"));
    expect(cancel).toBeTruthy();
    (cancel as HTMLButtonElement).click();
    await nextTick();
    expect(wrapper.emitted("cancel")).toHaveLength(1);
    expect(confirmButton().dataset.tone).toBe("danger");
    wrapper.unmount();
  });

  it("forwards confirmTestId to the confirm button", async () => {
    const wrapper = await mountDialog({ confirmTestId: "confirm-clear" });
    expect(document.querySelector("[data-testid='confirm-clear']")).not.toBeNull();
    wrapper.unmount();
  });
});
