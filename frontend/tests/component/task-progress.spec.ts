import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import TaskProgress from "@/components/tasks/TaskProgress.vue";
import { i18n } from "@/i18n";

function mountProgress(props: Record<string, unknown> = {}) {
  return mount(TaskProgress, {
    props: { progress: 0, status: "running", ...props },
    global: { plugins: [i18n] },
  });
}

describe("TaskProgress", () => {
  it("renders a determinate bar with counts", () => {
    const wrapper = mountProgress({
      progress: 0.72,
      counts: { done: 42118, total: 51204 },
    });

    const bar = wrapper.get('[role="progressbar"]');
    expect(wrapper.find(".progress").exists()).toBe(true);
    expect(bar.attributes("aria-valuenow")).toBe("72");
    expect(bar.attributes("aria-valuemin")).toBe("0");
    expect(bar.attributes("aria-valuemax")).toBe("100");
    expect(wrapper.text()).toContain("72%");
    expect(wrapper.text()).toContain("42,118 / 51,204");
  });

  it("shows an indeterminate state instead of a fake percentage", () => {
    const wrapper = mountProgress({ progress: 0, status: "running" });

    expect(wrapper.text()).toContain("进行中");
    expect(wrapper.text()).not.toContain("0%");
    expect(wrapper.classes()).toContain("task-progress--indeterminate");
    expect(wrapper.attributes("data-tone")).toBe("info");
  });

  it("switches to warning and explains a requested cancel", () => {
    const wrapper = mountProgress({ progress: 0.5, cancelRequested: true });

    expect(wrapper.attributes("data-tone")).toBe("warning");
    expect(wrapper.text()).toContain("已请求取消，将在当前条目完成后停止");
  });

  it("uses the success tone for a finished task", () => {
    const wrapper = mountProgress({ progress: 1, status: "succeeded" });

    expect(wrapper.attributes("data-tone")).toBe("success");
  });

  it("uses muted copy for pending tasks", () => {
    const wrapper = mountProgress({ progress: 0, status: "pending" });

    expect(wrapper.text()).toContain("等待中");
    expect(wrapper.attributes("data-tone")).toBe("muted");
  });

  it("clamps out-of-range progress", () => {
    expect(
      mountProgress({ progress: -1 }).get('[role="progressbar"]').attributes("aria-valuenow"),
    ).toBe("0");
    expect(
      mountProgress({ progress: 2 }).get('[role="progressbar"]').attributes("aria-valuenow"),
    ).toBe("100");
  });
});
