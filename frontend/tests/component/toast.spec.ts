import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { nextTick } from "vue";
import { describe, expect, it, vi } from "vitest";
import ToastHost from "@/components/base/ToastHost.vue";
import { i18n } from "@/i18n";
import { useToastStore } from "@/stores/toast";

describe("toast store", () => {
  it("adds and auto-dismisses messages", async () => {
    vi.useFakeTimers();
    setActivePinia(createPinia());
    const toast = useToastStore();

    toast.push("success", "已保存");
    expect(toast.toasts).toHaveLength(1);

    await vi.advanceTimersByTimeAsync(4000);
    expect(toast.toasts).toHaveLength(0);
  });

  it("dismisses immediately", () => {
    setActivePinia(createPinia());
    const toast = useToastStore();
    toast.push("info", "提示");
    toast.dismiss(toast.toasts[0]!.id);
    expect(toast.toasts).toHaveLength(0);
  });
});

describe("ToastHost", () => {
  it("renders status and alert roles by tone", async () => {
    setActivePinia(createPinia());
    const toast = useToastStore();
    const wrapper = mount(ToastHost, { global: { plugins: [i18n] } });

    toast.push("success", "已保存");
    toast.push("error", "保存失败");
    await nextTick();

    expect(wrapper.get(".toast-host").classes()).toContain("toast");
    expect(wrapper.get('[role="status"]').text()).toContain("已保存");
    expect(wrapper.get('[role="status"]').classes()).toContain("alert-success");
    expect(wrapper.get('[role="alert"]').text()).toContain("保存失败");
    expect(wrapper.get('[role="alert"]').classes()).toContain("alert-error");
    wrapper.unmount();
  });
});
